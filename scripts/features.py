"""Frozen features. The only selectable input is the dev snapshot from dev_data.py."""
import argparse
import bisect
import csv
import json
import os
import time
from itertools import groupby
from pathlib import Path

import numpy as np

from dev_data import DATA, DEV, FEAT, OUT, EPS, clean, rows, runtime

RATE = 16000
HOP = 320
FILLERS = set("eee ııı şey yani işte hani aslında falan böyle".split())
# is_untranscribed is the binary kind flag, never a gap duration.
LEX = ["filler", "repeat_prev5", "repeat_ngram", "is_untranscribed"]
PROS = ["duration", "rms", "silent_ratio", "f0_mean", "f0_slope", "spectral_flatness",
        "pause_before", "pause_after", "context_rms", "context_silent_ratio"]
MODELS = Path("data/raw/models")
os.environ.update(HF_HUB_OFFLINE="1", TOKENIZERS_PARALLELISM="false",
                  HF_HOME=str((MODELS/"cache").resolve()), PYTORCH_ENABLE_MPS_FALLBACK="1")


def recordings(records):
    for key, g in groupby(records, key=lambda r:(r["episode"],r["speaker"])):
        yield key, list(g)


def audio(key):
    ep, sp = key
    if ep not in EPS:
        raise ValueError(ep)
    return np.memmap(DATA/"asr"/"work"/f"{ep}_{sp}.f32", mode="r", dtype="<f4")


def lexical(group):
    """Return context, time-free lexical flags, and the adjacent-repeat rule."""
    w = [r for r in group if r["kind"]=="word"]
    token = [clean(r["text"]) for r in w]
    starts = [r["src_start_s"] for r in w]
    j = 0
    for r in group:
        gap = r["kind"]=="voiced_gap"
        word = clean(r["text"])
        lo = bisect.bisect_left(starts, r["src_start_s"]-30, 0, j)
        before = token[lo:j]
        repeat = False
        if word:
            # A contiguous 2- or 3-gram ending here must have occurred earlier,
            # entirely within the history, without sharing words with this instance.
            for n in (2, 3):
                if len(before)+1 >= 2*n:
                    target = before[-(n-1):]+[word]
                    if any(before[k:k+n] == target for k in range(len(before)-2*n+2)):
                        repeat = True
        first_copy = bool(word and j+1 < len(w) and token[j+1] == word)
        flags = [word in FILLERS, bool(word and word in token[max(0,j-5):j]), repeat, gap]
        left = [v["text"] for v in w[max(0,j-10):j]]
        j += int(not gap)
        right = [v["text"] for v in w[j:j+10]]
        context = " ".join(left+["[ADAY]", r["text"] or "[MASK]", "[ADAY]"]+right)
        yield context, flags, first_copy or flags[0] or gap


def pitch(signal):
    import librosa
    # Non-overlapping frame centers with padding across 60 s processing blocks.
    block = RATE*60
    result = []
    for a in range(0, len(signal), block):
        b = min(len(signal),a+block)
        lo, hi = max(a-RATE,0), min(len(signal),b+RATE)
        f0, _, _ = librosa.pyin(np.asarray(signal[lo:hi]), fmin=65, fmax=400, sr=RATE,
                                frame_length=1024, hop_length=HOP, resolution=0.25)
        result.append(f0[(a-lo)//HOP:(b-lo+HOP-1)//HOP])
    return np.concatenate(result)


def prosody(key, group, threshold):
    x = audio(key)
    frames = x[:len(x)//HOP*HOP].reshape(-1,HOP)
    energy = np.einsum("ij,ij->i", frames, frames)/HOP
    silent = energy < 10**(threshold/10)
    window = np.hanning(HOP).astype(np.float32)
    flatness = []
    for i in range(0, len(frames), 2500):
        power = np.abs(np.fft.rfft(frames[i:i+2500]*window))**2 + 1e-12
        flatness.append(np.exp(np.log(power).mean(1))/power.mean(1))
    flatness = np.concatenate(flatness)
    f0 = pitch(x)
    for i, r in enumerate(group):
        start, end = r["src_start_s"], r["src_end_s"]
        a = min(int(start*RATE/HOP),len(frames)-1)
        b = min(len(frames),max(a+1,int(np.ceil(end*RATE/HOP))))
        u, v = max(0,a-25), min(len(frames),b+25)
        f = f0[a:b]
        t = np.flatnonzero(np.isfinite(f))
        mean, slope = 0., 0.
        if len(t):
            mean = f[t].mean()
            if len(t)>1:
                dt = (t-t.mean())*(HOP/RATE)
                slope = np.dot(dt, f[t]-mean)/np.dot(dt,dt)
        prev = group[i-1]["src_end_s"] if i else 0
        nxt = group[i+1]["src_start_s"] if i+1 < len(group) else len(x)/RATE
        yield [r["dur_s"], np.sqrt(energy[a:b].mean()), silent[a:b].mean(), mean, slope,
               flatness[a:b].mean(), start-prev, nxt-end,
               np.sqrt(energy[u:v].mean()), silent[u:v].mean()]


def save(name, arr, count):
    x = np.asarray(arr, np.float32)
    if len(x) != count or not np.isfinite(x).all():
        raise ValueError(name)
    np.save(FEAT/f"{name}.npy", x)
    print(name, x.shape, flush=True)


def linguistic(records):
    contexts, flags, rule = zip(*(row for _,g in recordings(records) for row in lexical(g)))
    save("text_lex", flags, len(records))
    np.save(FEAT/"rule_filler.npy", np.asarray(rule, dtype=np.int8))
    return contexts


def acoustic(records):
    thresholds = {(r["episode"],r["speaker"]):float(r["threshold_dbfs"])
                  for r in csv.DictReader((OUT/"energy_thresholds.csv").read_text().splitlines())}
    output = []
    for key, group in recordings(records):
        print("pYIN", key, flush=True)
        output.extend(prosody(key, group, thresholds[key]))
    save("audio_pros", output, len(records))


def torch_device():
    import torch
    torch.set_num_threads(4)
    torch.manual_seed(0)
    return "mps" if torch.backends.mps.is_available() else "cpu"


def bert(contexts):
    import torch
    from transformers import BertModel, BertTokenizerFast
    device = torch_device()
    path = MODELS/"bert"
    tok = BertTokenizerFast.from_pretrained(path, local_files_only=True)
    model = BertModel.from_pretrained(path, local_files_only=True, add_pooling_layer=False)
    model.eval().requires_grad_(False).to(device)
    print("bert", device, flush=True)
    order = sorted(range(len(contexts)), key=lambda i:len(contexts[i]))
    result = np.empty((len(order), model.config.hidden_size), np.float32)
    with torch.inference_mode():
        for i in range(0,len(order),64):
            ids = order[i:i+64]
            batch = tok([contexts[k] for k in ids], padding=True, return_tensors="pt",
                        return_special_tokens_mask=True, pad_to_multiple_of=8)
            mask = (batch["attention_mask"]*(1-batch.pop("special_tokens_mask"))).to(device)
            z = model(**batch.to(device)).last_hidden_state
            result[ids] = ((z*mask[:,:,None]).sum(1)/mask.sum(1)[:,None]).cpu().numpy()
            if i%2048==0:
                print(i, len(order), flush=True)
    save("text_bert", result, len(order))


def ssl(records):
    import torch
    from transformers import Wav2Vec2Model
    device = torch_device()
    model = Wav2Vec2Model.from_pretrained(MODELS/"xlsr", local_files_only=True, weights_only=True)
    mid = model.config.num_hidden_layers//2
    # Request the input of block mid+1 to avoid applying the final encoder norm.
    model.encoder.layers = model.encoder.layers[:mid+1]
    model.eval().requires_grad_(False).to(device)
    print("xlsr", device, "layer", mid, flush=True)
    waves = {k:audio(k) for k,_ in recordings(records)}
    result = np.empty((len(records),model.config.hidden_size),np.float32)
    order = sorted(range(len(records)), key=lambda i: records[i]["dur_s"])
    with torch.inference_mode():
        for i in range(0,len(order),24):
            ids = order[i:i+24]
            clips = []
            for k in ids:
                r = records[k]
                x = waves[r["episode"],r["speaker"]]
                a = max(0,round((r["src_start_s"]-.5)*RATE))
                b = min(len(x),round((r["src_end_s"]+.5)*RATE))
                clip = x[a:b]
                clips.append((clip-clip.mean()) / np.sqrt(clip.var()+1e-7))
            n = np.array([len(c) for c in clips])
            size = int(np.ceil(n.max()/1600))*1600
            inputs = np.zeros((len(ids),size),np.float32)
            for j,c in enumerate(clips):
                inputs[j,:len(c)] = c
            mask = (np.arange(size)<n[:,None]).astype(np.int32)
            z = model(torch.from_numpy(inputs).to(device),
                      attention_mask=torch.from_numpy(mask).to(device),
                      output_hidden_states=True).hidden_states[mid]
            lengths = model._get_feat_extract_output_lengths(torch.as_tensor(n))
            valid = (torch.arange(z.shape[1]) < lengths[:,None]).to(device)
            result[ids] = ((z*valid[:,:,None]).sum(1)/valid.sum(1)[:,None]).cpu().numpy()
            if i%960==0:
                print(i, len(order), flush=True)
    save("audio_ssl", result, len(records))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=["audio_pros","text_bert","audio_ssl","text_lex","check"])
    stage = parser.parse_args().stage
    start = time.perf_counter()
    records = rows(DEV/"units_dev.jsonl")
    if {r["episode"] for r in records}!=set(EPS) or any(r["split"]!="dev" for r in records):
        raise ValueError("Dev only")
    for r in records:
        for field in ("label","in_content_cut","ambiguous"):
            del r[field]
    ids = [r["cand_id"] for r in records]
    if stage=="text_lex":
        (FEAT/"cand_ids.json").write_text(json.dumps(ids)+"\n")
        linguistic(records)
    else:
        if ids != json.loads((FEAT/"cand_ids.json").read_text()):
            raise ValueError("Feature order mismatch")
        if stage=="audio_pros":
            acoustic(records)
        elif stage=="text_bert":
            bert([ctx for _,g in recordings(records) for ctx,_,_ in lexical(g)])
        elif stage=="audio_ssl":
            ssl(records)
        else:
            columns = {"audio_pros":PROS, "text_lex":LEX}
            for block in ("audio_pros","text_lex","audio_ssl","text_bert"):
                arr = np.load(FEAT/f"{block}.npy",mmap_mode="r")
                if not np.isfinite(arr).all() or len(arr)!=len(ids):
                    raise ValueError(block)
                columns.setdefault(block,[f"{block}_{i}" for i in range(arr.shape[1])])
                if len(columns[block])!=arr.shape[1]:
                    raise ValueError(block)
            (FEAT/"columns.json").write_text(json.dumps(columns,indent=2)+"\n")
            print({k:len(v) for k,v in columns.items()})
    runtime(stage,start)


if __name__=="__main__":
    main()


"""Candidate-only WordPiece pooling and alternate-ASR features for fixed dev units."""
import argparse
import bisect
import json
import time
from pathlib import Path

import numpy as np

from dev_data import DATA, DEV, EPS, FEAT, rows, clean, csv_out
from features import MODELS, FILLERS, lexical, recordings, torch_device

ROOT = Path("results/v2")
DIR = FEAT/"v2"


def records():
    data = rows(DEV/"units_dev.jsonl")
    assert {r["episode"] for r in data} == set(EPS) and all(r["split"]=="dev" for r in data)
    assert json.loads((FEAT/"cand_ids.json").read_text()) == [r["cand_id"] for r in data]
    return data


def alternative(key, group, version):
    ep, sp = key
    words = json.loads((DATA/"asr"/f"{ep}_{sp}.{version}.words.json").read_text())["words"]
    words.sort(key=lambda x:x["start"])
    starts = [w["start"] for w in words]
    texts = [w["text"] for w in words]
    for r in group:
        a,b = r["src_start_s"], r["src_end_s"]
        j = bisect.bisect_left(starts,b)
        matched = [i for i in range(j-1,-1,-1) if words[i]["end"]>a]
        i = min(matched,default=j)
        own = " ".join(texts[t] for t in reversed(matched))
        context = " ".join(texts[max(0,i-10):i]+["[ADAY]",own or "[MASK]","[ADAY]"]+texts[j:j+10])
        before = [clean(t) for t in texts[bisect.bisect_left(starts,a-30,0,i):i]]
        token = clean(own)
        repeat = False
        if token:
            for n in (2,3):
                target = before[-(n-1):]+[token]
                if any(before[k:k+n]==target for k in range(len(before)-2*n+2)):
                    repeat = True
        flags = [token in FILLERS, bool(token and token in [clean(w) for w in texts[max(0,i-5):i]]),
                 repeat, not own]
        yield context, flags, token


def extract(version):
    start = time.perf_counter()
    import torch
    from transformers import BertTokenizerFast, BertModel
    device = torch_device()
    path = MODELS/"bert"
    tok = BertTokenizerFast.from_pretrained(path,local_files_only=True)
    model = BertModel.from_pretrained(path,local_files_only=True,add_pooling_layer=False)
    model.eval().requires_grad_(False).to(device)
    data = records()
    folder = DIR/version
    folder.mkdir(parents=True,exist_ok=True)
    if version=="clean":
        contexts = [c for _,g in recordings(data) for c,_,_ in lexical(g)]
    else:
        contexts, flags, words = zip(*(item for k,g in recordings(data) for item in alternative(k,g,version)))
        np.save(folder/"text_lex.npy",np.array(flags,np.float32))
        (folder/"word_keys.json").write_text(json.dumps(words,ensure_ascii=False))
    order = sorted(range(len(contexts)),key=lambda i:len(contexts[i]))
    full = np.empty((len(data),model.config.hidden_size),np.float32)
    own = np.empty_like(full)
    with torch.inference_mode():
        for i in range(0,len(order),64):
            ids = order[i:i+64]
            texts = [contexts[k] for k in ids]
            batch = tok(texts,padding=True,return_tensors="pt",return_special_tokens_mask=True,
                        return_offsets_mapping=True,pad_to_multiple_of=8)
            offsets = batch.pop("offset_mapping")
            mask = batch["attention_mask"]*(1-batch.pop("special_tokens_mask"))
            # Offsets refer to characters, not audio time. Exclude both markers.
            left = torch.tensor([s.index("[ADAY]")+6 for s in texts])[:,None]
            right = torch.tensor([s.rindex("[ADAY]") for s in texts])[:,None]
            target = (offsets[:,:,1]>left) & (offsets[:,:,0]<right) & mask.bool()
            if not target.any(dim=1).all():
                raise ValueError("Empty target span")
            z = model(**batch.to(device)).last_hidden_state
            for dest, m in ((full,mask),(own,target)):
                m = m.to(device)
                dest[ids] = ((z*m[:,:,None]).sum(1)/m.sum(1)[:,None]).cpu().numpy()
            if i%4096==0:
                print(version,i,flush=True)
    assert np.isfinite(own).all() and np.isfinite(full).all()
    if version=="clean":
        ref = np.load(FEAT/"text_bert.npy",mmap_mode="r")
        delta = float(np.max(np.abs(ref-full)))
        assert delta < 1e-4, delta
        cols = json.loads((FEAT/"columns.json").read_text())
        cols["text_token"] = [f"text_token_{k}" for k in range(own.shape[1])]
        cols["text_target"] = ["smoothed_cut_probability"]
        (ROOT/"columns.json").write_text(json.dumps(cols,indent=2)+"\n")
    else:
        delta = None
        np.save(folder/"text_bert.npy",full)
    np.save(folder/"text_token.npy",own)
    report = dict(variant=version,units=len(data),token_dim=own.shape[1],
                  context_max_error=delta,elapsed_s=round(time.perf_counter()-start,3))
    csv_out(ROOT/f"features_{version}.csv",[report])
    print(report,flush=True)


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("variant",choices=["clean","plain","small"],nargs="+")
    for v in parser.parse_args().variant:
        extract(v)


"""Fixed, seeded 10 dB white noise in each unit's existing half-second context."""
import csv
import time
from pathlib import Path

import numpy as np

from dev_data import FEAT, OUT, csv_out
from features import audio, pitch, HOP, RATE, MODELS, torch_device
from features_v2 import records, DIR
from v2_core import runtime

FOLDER = DIR/"noise"
SEED = 617


def windows(data):
    waves = {k:audio(k) for k in sorted({(r["episode"],r["speaker"]) for r in data})}
    for i,r in enumerate(data):
        x = waves[r["episode"],r["speaker"]]
        a,b = round(r["src_start_s"]*RATE),round(r["src_end_s"]*RATE)
        lo,hi = max(0,a-RATE//2),min(len(x),b+RATE//2)
        orig = x[lo:hi]
        power = np.mean(orig**2,dtype=np.float64)
        rng = np.random.default_rng([SEED,i])
        z = rng.standard_normal(len(orig),dtype=np.float32)
        if power:
            z *= np.sqrt(power/(10*np.mean(z*z,dtype=np.float64)))
            snr = float(10*np.log10(power/np.mean(z*z,dtype=np.float64)))
            assert abs(snr-10)<1e-4
        else:
            z.fill(0)
            snr = None
        yield orig+z,a-lo,b-lo,lo,snr


def spectrum(x):
    frames = x.reshape(-1,HOP)
    energy = np.einsum("ij,ij->i",frames,frames)/HOP
    power = np.abs(np.fft.rfft(frames*np.hanning(HOP).astype(np.float32)))**2+1e-12
    flat = np.exp(np.log(power).mean(1))/power.mean(1)
    return energy,flat


def acoustic(data):
    # Use the same 20 ms grid as clean. Recompute energy, pitch and spectral
    # descriptors, keeping annotations, pause boundaries and dB thresholds fixed.
    thresholds = {(r["episode"],r["speaker"]):10**(float(r["threshold_dbfs"])/10)
        for r in csv.DictReader((OUT/"energy_thresholds.csv").read_text().splitlines())}
    result = np.load(FEAT/"audio_pros.npy").copy()
    stream = windows(data)
    snrs = []
    for offset in range(0,len(data),50):
        slices, batch = [], []
        cursor = 0
        for i in range(offset,min(len(data),offset+50)):
            clip, a, b, lo, snr = next(stream)
            if snr is not None:
                snrs.append(snr)
            left = lo%HOP
            # Guard bands keep adjacent units apart in batched pYIN.
            padded = np.pad(clip,(10*HOP+left,10*HOP+(-(len(clip)+left))%HOP))
            batch.append(padded)
            first = cursor+10
            last = cursor+len(padded)//HOP-10
            ia, ib = first+(a+left)//HOP, first+(b+left+HOP-1)//HOP
            slices.append((i,ia,ib,first,last))
            cursor += len(padded)//HOP
        wave = np.concatenate(batch)
        f0 = pitch(wave)
        energy,flat = spectrum(wave)
        for i,a,b,u,v in slices:
            r = data[i]
            th = thresholds[r["episode"],r["speaker"]]
            f = f0[a:b]
            t = np.flatnonzero(np.isfinite(f))
            mean, slope = 0.,0.
            if len(t):
                mean = f[t].mean()
                if len(t)>1:
                    dt = (t-t.mean())*(HOP/RATE)
                    slope = np.dot(dt,f[t]-mean)/np.dot(dt,dt)
            result[i,1:6] = [np.sqrt(energy[a:b].mean()),(energy[a:b]<th).mean(),
                             mean,slope,flat[a:b].mean()]
            result[i,8:] = [np.sqrt(energy[u:v].mean()),(energy[u:v]<th).mean()]
        if offset%2000==0:
            print(offset,flush=True)
    assert np.isfinite(result).all()
    np.save(FOLDER/"audio_pros.npy",result)
    csv_out(Path("results/v2/noise_check.csv"),[dict(seed=SEED,windows=len(data),silent=len(data)-len(snrs),
            min_db=min(snrs),max_db=max(snrs),mean_db=np.mean(snrs))])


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
    clips_by_id = [w[0] for w in windows(records)]
    result = np.empty((len(records),model.config.hidden_size),np.float32)
    order = sorted(range(len(records)), key=lambda i: records[i]["dur_s"])
    with torch.inference_mode():
        for i in range(0,len(order),24):
            ids = order[i:i+24]
            clips = []
            for k in ids:
                clip = clips_by_id[k]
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
    assert np.isfinite(result).all()
    np.save(FOLDER/"audio_ssl.npy",result)


if __name__=="__main__":
    import sys
    start = time.perf_counter()
    FOLDER.mkdir(exist_ok=True, parents=True)
    stage = sys.argv[1]
    {"pros":acoustic,"ssl":ssl}[stage](records())
    runtime("noise_"+stage,start)


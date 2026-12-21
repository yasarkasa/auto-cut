"""Shared fit-only functions for the v2 trial, full-dev refit and held-out perturbations."""
import csv
import json
import time
from collections import Counter
from pathlib import Path

import numpy as np
from sklearn.decomposition import PCA
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

from dev_data import DEV, EPS, FEAT, clean, rows, csv_out
from train_eval import BLOCKS as V1, SEEDS

ROOT = Path("results/v2")
V2 = {k:tuple(x for b in blocks for x in
               ((b,"text_token") if b=="text_bert" else (b,"text_target") if b=="text_lex" else (b,)))
      for k,blocks in V1.items()}
M = 20


def runtime(stage, start):
    import resource
    dt = time.perf_counter()-start
    row = dict(stage=stage, elapsed_s=round(dt,3),rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    csv_out(ROOT/f"{stage}_runtime.csv",[row])
    print(row,flush=True)


def target_map(keys,y):
    """Only training labels are accepted by this function. Gaps use the training prior."""
    n, pos = Counter(), Counter()
    for word,label in zip(keys,y,strict=True):
        if word:
            n[word]+=1
            pos[word]+=int(label)
    prior = float(np.mean(y))
    return dict(prior=prior, rates={w:(pos[w]+M*prior)/(n[w]+M) for w in n})


def apply_target(table,keys):
    return np.array([table["rates"].get(w,table["prior"]) for w in keys])[:,None]


def train_target(keys,ep,y):
    if len(set(ep))>1:
        x = np.zeros((len(y),1))
        for s in sorted(set(ep)):
            mask = ep==s
            x[mask] = apply_target(target_map(keys[~mask],y[~mask]),keys[mask])
        return x
    # Inner singleton fit: remove this row from BOTH the numerator and the prior.
    n = Counter(keys)
    pos = Counter(keys[y==1])
    prior = (y.sum()-y)/(len(y)-1)
    return np.array([((pos[k]-int(label)+M*p)/(n[k]-1+M) if k else p)
                     for k,label,p in zip(keys,y,prior,strict=True)])[:,None]


def fit_blocks(feats,train,keys,ep,train_y,seed):
    """Fitted blocks use only masked rows. train_y is already restricted by the caller."""
    blocks, x = {}, {}
    for name,data in feats.items():
        table = None
        if name=="text_target":
            raw = train_target(keys[train],ep[train],train_y)
            table = target_map(keys[train],train_y)
        else:
            raw = data[train]
        scaler = StandardScaler().fit(raw)
        z = scaler.transform(raw)
        pca = scale = None
        if name in ("audio_ssl","text_bert","text_token"):
            pca = PCA(n_components=128,svd_solver="randomized",iterated_power=4,
                      random_state=seed).fit(z)
            z = pca.transform(z)
            scale = StandardScaler().fit(z)
            z = scale.transform(z)
        blocks[name] = (table,scaler,pca,scale)
        x[name] = z
    return blocks,x


def transform(blocks,feats,keys,mask):
    out = {}
    for name,raw in feats.items():
        table,scaler,pca,scale = blocks[name]
        data = apply_target(table,keys[mask]) if name=="text_target" else raw[mask]
        u = scaler.transform(data)
        out[name] = scale.transform(pca.transform(u)) if pca is not None else u
    return out


def matrix(x,blocks):
    return np.column_stack([x[b] for b in blocks]).astype(np.float64)


def load_dev(version):
    data = rows(DEV/"units_dev.jsonl")
    assert {r["episode"] for r in data}==set(EPS) and all(r["split"]=="dev" for r in data)
    assert [r["cand_id"] for r in data]==json.loads((FEAT/"cand_ids.json").read_text())
    ids = np.array([i for i,r in enumerate(data) if r["label"] in (0,1) and
                    not r["ambiguous"] and not r["in_content_cut"]])
    u = [data[i] for i in ids]
    keys = np.array([clean(r["text"]) for r in u])
    ep,y = np.array([r["episode"] for r in u]),np.array([r["label"] for r in u])
    f = {b:np.load(FEAT/f"{b}.npy",mmap_mode="r")[ids] for b in ("audio_pros","text_lex","audio_ssl","text_bert")}
    if version=="v2":
        f.update(text_token=np.load(FEAT/"v2/clean/text_token.npy",mmap_mode="r")[ids],text_target=None)
    return u,ids,keys,ep,y,f


def fit_model(x,y,c):
    return LogisticRegression(C=c,solver="lbfgs",max_iter=1000,tol=1e-7).fit(x,y)


def choices(version):
    path = Path("results")/version/"dev/fold_choices.csv"
    return {(r["system"],int(r["seed"]),r["held_out"]):(float(r["C"]),float(r["threshold"]))
            for r in csv.DictReader(path.read_text().splitlines())}


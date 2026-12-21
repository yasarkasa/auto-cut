"""Robustness tests on dev only. No fitted release model is evaluated in-sample."""
import json
import time
import csv
from pathlib import Path
from collections import defaultdict

import numpy as np
from scipy.special import expit

from dev_data import EPS, DEV, FEAT, csv_out, dump, rows
from freeze_dev import verify
from v2_core import SEEDS, V1, choices, fit_blocks, transform, matrix, fit_model, load_dev, runtime

DEST = Path("results/robustness")
PRED = DEST/"predictions"
ALTS = {"text_small_asr":"small","text_plain_whisper":"plain","audio_noise_10db":"noise"}
REPS = 100
FIXED = ("early","audio","text","late","early_no_bert","early_no_ssl","text_lex_only")
CLEAN = Path("results/v1/predictions")


def inputs(ids, f):
    out = {}
    for name, folder in ALTS.items():
        blocks = ("audio_ssl","audio_pros") if folder=="noise" else ("text_bert","text_lex")
        out[name] = {k:np.load(FEAT/"v2"/folder/f"{k}.npy",mmap_mode="r")[ids] for k in blocks}
        for k,x in out[name].items():
            assert x.shape==f[k].shape and np.isfinite(x).all()
    return out


def shuffled_indices(ep, kind):
    rng = np.random.default_rng(20261221)
    out = np.empty((REPS,len(ep)),np.int32)
    for r in range(REPS):
        for name in sorted(set(ep)):
            for state in ("word","voiced_gap"):
                ids = np.flatnonzero((ep==name)&(kind==state))
                # Derangement, shared across seeds and models, within a single stratum.
                assert len(ids)>1
                while True:
                    other = rng.permutation(ids)
                    if (ids!=other).all():
                        break
                out[r,ids] = other
    assert np.all(out!=np.arange(len(ep))) and np.all(ep[out]==ep) and np.all(kind[out]==kind)
    return out


def inner_grid(f,keys,ep,y,seed,params):
    # Reconstruct only the first-stage probabilities required by late fusion.
    grid = {}
    for src in EPS:
        train = ep==src
        blocks,x = fit_blocks(f,train,keys,ep,y[train],seed)
        val = ~train
        z = transform(blocks,f,keys,val)
        for dst in EPS:
            if src==dst:
                continue
            held, = set(EPS)-{src,dst}
            for model in ("audio","text"):
                c,_ = params[model,seed,held]
                names=V1[model]
                estimator = fit_model(matrix(x,names),y[train],c)
                p = estimator.predict_proba(matrix(z,names))[:,1]
                grid[model,src,dst] = np.clip(p[ep[val]==dst],1e-10,1-1e-10)
    return grid


def late_model(grid,ep,y,hold):
    a,b=sorted(set(EPS)-{hold})
    vals = np.column_stack([np.r_[grid[k,b,a],grid[k,a,b]] for k in ("audio","text")])
    return fit_model(vals,np.r_[y[ep==a],y[ep==b]],1.)


def logit_parts(estimator, names, inputs):
    # Separate the linear logit exactly. Permuting the entire text block is then
    # a vector index operation, without any changes to fitted weights.
    parts = {"audio":np.zeros(len(inputs[names[0]])),"text":np.zeros(len(inputs[names[0]]))}
    offset=0
    for name in names:
        z=inputs[name].astype(np.float64)
        end=offset+z.shape[1]
        parts[name.split("_")[0]] += z @ estimator.coef_[0,offset:end]
        offset=end
    return parts["audio"]+estimator.intercept_[0],parts["text"]


def run_fold(f,variants,keys,ep,y,hold,seed,params,grid,perm):
    train=ep!=hold
    val=~train
    blocks,x=fit_blocks(f,train,keys,ep,y[train],seed)
    clean=transform(blocks,f,keys,val)
    test={"clean":clean}
    for condition,changes in variants.items():
        test[condition]={**clean,**transform(blocks,changes,keys,val)}
    scores={k:{} for k in [*test,"text_missing","text_shuffled"]}
    for system,names in V1.items():
        c,t=params[system,seed,hold]
        model=fit_model(matrix(x,names),y[train],c)
        for cond,z in test.items():
            p = model.predict_proba(matrix(z,names))[:,1]
            scores[cond][system]=(np.clip(p,1e-10,1-1e-10)[None,:],t)
        a,l=logit_parts(model,names,clean)
        assert np.allclose(expit(a+l),scores["clean"][system][0][0],atol=1e-9,rtol=0)
        scores["text_shuffled"][system]=(expit(a[None,:]+l[perm]),t)
    meta=late_model(grid,ep,y,hold)
    for cond in (*test,"text_shuffled"):
        p=expit(meta.intercept_[0]+sum(w*scores[cond][k][0] for w,k in zip(meta.coef_[0],("audio","text"))))
        scores[cond]["late"]=(p,params["late",seed,hold][1])
    # No text-only predictions when text is unavailable. Early uses the audio
    # classifier's own training-fold threshold, including in the OR system.
    for system in ("audio","early","late","early_no_bert"):
        scores["text_missing"][system]=scores["clean"]["audio"]
    return scores


def collect(u,keys,ep,y,f,variants,seed,params,perms):
    out={}
    grid=inner_grid(f,keys,ep,y,seed,params)
    for hold in EPS:
        val=ep==hold
        lookup=np.flatnonzero(val)
        p=np.searchsorted(lookup,perms[:,val])
        assert np.array_equal(lookup[p],perms[:,val])
        scores=run_fold(f,variants,keys,ep,y,hold,seed,params,grid,p)
        for cond,systems in scores.items():
            for system,(probs,t) in systems.items():
                if (cond,system) not in out:
                    out[cond,system]=(np.full((len(probs),len(ep)),np.nan),np.full(len(ep),np.nan))
                v,threshold=out[cond,system]
                v[:,val]=probs
                threshold[val]=t
    error=0.
    for k in FIXED:
        ref=rows(CLEAN/f"{k}_clean_{seed}.jsonl")
        actual,thr=out["clean",k]
        assert len(ref)==len(u) and all(a["cand_id"]==b["cand_id"] for a,b in zip(ref,u))
        assert np.array_equal(thr,[r["threshold"] for r in ref])
        assert np.array_equal((actual[0]>=thr),[r["pred"] for r in ref])
        error=max(error,float(np.max(np.abs(actual[0]-[r["score"] for r in ref]))))
    assert error<1e-6,error
    print("validated seed",seed,"max clean score difference",error,flush=True)
    return out,error


def store_scores(u,ep,cb,result,seed):
    for (cond,sys),(p,thr) in list(result.items()):
        assert np.isfinite(p).all() and np.isfinite(thr).all()
        if sys=="early":
            result[cond,"cutback+early"]=(np.maximum(p,cb[None,:]),thr)
    for (cond,system),(p,thr) in result.items():
        if cond=="clean":
            continue
        valid = cb>=0 if system.startswith("cutback") else np.ones(len(ep),bool)
        if cond=="text_shuffled":
            np.savez_compressed(PRED/f"{system}_{cond}_{seed}.npz",
                rows=np.flatnonzero(valid),score=p[:,valid],threshold=thr[valid],
                pred=(p[:,valid]>=thr[valid]).astype(np.uint8))
        else:
            mods = ["audio"] if system=="audio" or cond=="text_missing" else (
                   ["text"] if system.startswith("text") else ["audio","text"])
            dump(PRED/f"{system}_{cond}_{seed}.jsonl",
                 (dict(cand_id=u[i]["cand_id"],system_id=system,modalities=mods,
                       condition_id=cond,seed=seed,score=float(p[0,i]),threshold=float(thr[i]),
                       pred=int(p[0,i]>=thr[i])) for i in np.flatnonzero(valid)))


def measure(ep,y,cb,result,seed,durations):
    scopes={"dev123":EPS,"mecra12":EPS[:2],"mecra1":EPS[:1],"mecra2":EPS[1:2],"mecra3":EPS[2:]}
    for scope,episodes in scopes.items():
        seconds=sum(durations[k] for k in episodes)
        for subset in ("all","residual"):
            if subset=="residual" and "mecra3" in episodes:
                continue
            mask=np.isin(ep,episodes)
            if subset=="residual":
                mask &= cb==0
            for (cond,system),(p,thr) in result.items():
                if system.startswith("cutback") and "mecra3" in episodes:
                    continue
                pred = p[:,mask]>=thr[mask]
                fp = (pred & (y[mask]==0)).sum(1)
                fn = (~pred & (y[mask]==1)).sum(1)
                for i,(a,b) in enumerate(zip(fp,fn)):
                    yield dict(scope=scope,subset=subset,system=system,condition=cond,
                            seed=seed,repeat=i,n=int(mask.sum()),false_cut=int(a),missed_cut=int(b),
                            cpm=(a+b)*600/seconds)


def aggregate(reports):
    grouped=defaultdict(list)
    for r in reports:
        grouped[r["scope"],r["subset"],r["system"],r["condition"]].append(r)
    report=[]
    for (scope,subset,k,cond),v in grouped.items():
        scores=np.array([r["cpm"] for r in v])
        assert len(scores)==len(SEEDS)*(REPS if cond=="text_shuffled" else 1)
        quick=grouped[scope,subset,k,"clean"]
        delta=scores.mean()-np.mean([r["cpm"] for r in quick])
        report.append(dict(scope=scope,subset=subset,system=k,condition=cond,n=v[0]["n"],
            runs=len(scores),mean_cpm=round(scores.mean(),5),std=round(scores.std(),5),
            delta_vs_clean=round(delta,5),false_cut=round(np.mean([r["false_cut"] for r in v]),4),
            missed_cut=round(np.mean([r["missed_cut"] for r in v]),4)))
    csv_out(DEST/"all_metrics.csv",report)
    idx={(r["scope"],r["subset"],r["system"],r["condition"]):r["mean_cpm"] for r in report}
    targets=[("dev123","all","early"),("dev123","all","audio"),("dev123","all","text"),
             ("dev123","all","late"),("mecra2","all","cutback+early"),("mecra2","residual","early"),
             ("mecra12","all","cutback+early")]
    table=[]
    for cond in ("clean","text_missing","text_small_asr","text_plain_whisper","text_shuffled","audio_noise_10db"):
        row=dict(condition=cond)
        for t in targets:
            val=idx.get((*t,cond))
            row["_".join(t)]=None if val is None else round(val,2)
        table.append(row)
    csv_out(DEST/"summary.csv",table)
    for item in csv.DictReader(Path("results/v1/eval/systems.csv").read_text().splitlines()):
        scope=item["scope"].split("_")[0]
        subset="residual" if "residual" in item["scope"] else "all"
        if item["system"] in (*FIXED,"cutback+early"):
            assert abs(idx[scope,subset,item["system"],"clean"]-float(item["cpm"]))<1e-5


def main():
    start=time.perf_counter()
    frozen=verify()
    assert frozen["version"]=="v1"
    PRED.mkdir(parents=True,exist_ok=True)
    u,ids,keys,ep,y,f=load_dev("v1")
    durations=json.loads((DEV/"durations.json").read_text())
    variants=inputs(ids,f)
    lookup={r["cand_id"]:r["pred"] for r in rows(CLEAN/"cutback_clean_0.jsonl")}
    cb=np.array([lookup.get(r["cand_id"],-1) for r in u])
    assert np.array_equal(cb>=0,np.isin(ep,EPS[:2]))
    params=choices("v1")
    perm=shuffled_indices(ep,np.array([r["kind"] for r in u]))
    np.save(PRED/"permutations.npy",perm)
    (PRED/"cand_ids.json").write_text(json.dumps([r["cand_id"] for r in u]))
    reports,checks=[],[]
    for seed in SEEDS:
        pred,error=collect(u,keys,ep,y,f,variants,seed,params,perm)
        store_scores(u,ep,cb,pred,seed)
        assert np.array_equal(pred["text_missing","early"][0],pred["clean","audio"][0])
        assert np.array_equal(pred["text_missing","early"][1],pred["clean","audio"][1])
        checks.append(dict(seed=seed,max_clean_diff=error,clean_decisions_match=True,
                           audio_fallback=True,shuffles=REPS))
        reports.extend(measure(ep,y,cb,pred,seed,durations))
        del pred
    csv_out(DEST/"validation.csv",checks)
    csv_out(DEST/"runs.csv",reports)
    aggregate(reports)
    verify()
    runtime("robustness",start)


if __name__=="__main__":
    main()


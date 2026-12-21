"""Aggregate saved test decisions. Run from the repo root. Does not import any model or evaluator."""
import time
start=time.perf_counter()
import json, math, random, csv, resource, hashlib
from pathlib import Path
from collections import defaultdict
import numpy as np

R=Path("results/test")
P=R/"predictions"
O=Path("post-hoc/results")
O.mkdir(parents=True,exist_ok=True)
def read(p):
    with p.open() as f: return list(csv.DictReader(f))
def write(p,rs):
    with (O/p).open("w") as f:
        w=csv.DictWriter(f,list(rs[0]))
        w.writeheader()
        w.writerows(rs)
def rows(p):
    with p.open() as f: return list(map(json.loads,f))
def ci(a):
    v=np.sort(a)
    return v[int(.025*(len(v)-1))],v[int(.975*(len(v)-1))]
plan=json.loads((R/"opened.json").read_text())
for path,sha in {**plan["code"],**json.loads((R/"predictions.sha256.json").read_text())}.items():
    assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==sha
units=rows(Path("data/derived/test/units_all.jsonl"))
ids=[r["cand_id"] for r in units]
y=np.array([r["label"] if r["label"] is not None else -1 for r in units])
valid=(y>=0)
def predictions(name,cond,seed):
    data=rows(P/cond/f"{name}_{cond}_{seed}.jsonl")
    assert [r["cand_id"] for r in data]==ids
    pred=np.asarray([r["pred"] for r in data],dtype=np.int8)
    if cond!="text_shuffled": return pred[None,:]
    with np.load(P/"shuffles"/f"{name}_{seed}.npz") as f:
        out=f["pred"]
        assert np.array_equal(pred,out[0]) and len(out)==plan["shuffle_draws"]
        assert float(f["threshold"])==data[0]["threshold"] and np.array_equal(f["score"]>=f["threshold"],out)
        return out
cb=predictions("cutback","clean",0)[0]
secs=json.loads(Path("configs/episode_durations.json").read_text())["mecra4"]
window=180
n=math.ceil(secs/window)
dur=np.minimum(window,secs-window*np.arange(n))
widx=np.array([int(r["src_start_s"]//window) for r in units])
rng=random.Random(0)
draw=np.array([np.bincount([rng.randrange(n) for _ in range(n)],minlength=n) for _ in range(plan["boot"])])
rate=draw*600/(np.einsum('ij,j->i',draw,dur))[:,None]
sets={"all":valid,"residual":valid & (cb==0)}
def per_window(errors,mask):
    return np.stack([errors[:,mask & (widx==i)].sum(axis=1) for i in range(n)],axis=1)
def cpm(errors,mask):return per_window(errors,mask).sum(axis=1)*600/secs
ref={k:per_window((cb!=y)[None,:],m)[0] for k,m in sets.items()}
groups=defaultdict(list)
for split in sets:
    for r in read(R/f"eval/{split}/scores_test.csv"):
        groups[r["system"],r["condition"]].append((split,r))
out=[]; details=[]; effects=[]
clean={}
for name,cond in sorted(groups,key=lambda k:k[1]!="clean"):
    items=groups[name,cond]
    seeds=sorted({int(r["seed"]) for _,r in items})
    assert seeds==([0] if name in ["cutback","rule_filler","rule_dur"] else plan["seeds"])
    preds={s:predictions(name,cond,s) for s in seeds}
    for split,mask in sets.items():
        check=[r for k,r in items if k==split]
        assert len(check)==len(seeds)
        errors=[]; fp=[]; fn=[]; scores=[]
        for row in check:
            seed=int(row["seed"])
            p=preds[seed]
            wc=per_window(p!=y,mask)
            a=p[:,mask & (y==0)].sum(axis=1)
            b=(p[:,mask & (y==1)]==0).sum(axis=1)
            assert (wc.sum(axis=1)==a+b).all()
            vals=wc.sum(axis=1)*600/secs
            assert np.allclose([vals[0],*ci(np.einsum('ij,j->i',rate,wc[0])),*ci(np.einsum('ij,j->i',rate,wc[0]-ref[split])),a[0],b[0]],
                [float(row[k]) for k in ["corrections_per_10min","cpm_ci_low","cpm_ci_high",
                 "diff_cpm_ci_low","diff_cpm_ci_high","restore","recut"]],atol=1e-8,rtol=0)
            errors.extend(wc)
            fp.extend(a);fn.extend(b);scores.append(vals)
            if cond=="text_shuffled":
                for i,v in enumerate(vals):
                    lo,hi=ci(np.einsum('ij,j->i',rate,wc[i]))
                    details.append(dict(split=split,system=name,seed=seed,draw=i,cpm=v,low=lo,high=hi))
        err=np.mean(errors,axis=0)
        if cond=="clean": clean[name,split]=err
        delta=err-ref[split]
        lo,hi=ci(np.einsum('ij,j->i',rate,err))
        dl,dh=ci(np.einsum('ij,j->i',rate,delta))
        out.append(dict(split=split,system=name,condition=cond,n=mask.sum(),cut=y[mask].sum(),
           seeds=len(seeds),replicates=len(scores[0]),fp=np.mean(fp),fn=np.mean(fn),
           cpm=np.mean(scores),seed_sd=np.std(np.mean(scores,axis=1)),low=lo,high=hi,
           fn_reduction_vs_cb=ref[split].sum()-np.mean(fn)-(cb[mask & (y==0)]==1).sum(),delta_cb=delta.sum()*600/secs,delta_low=dl,delta_high=dh,
           delta_clean=(err-clean[name,split]).sum()*600/secs))
for split in sets:
    for name,base in [("early","audio"),("early","text"),("cutback+early","cutback"),("early","late")]:
        delta=clean[name,split]-clean[base,split]
        lo,hi=ci(np.einsum('ij,j->i',rate,delta))
        effects.append(dict(split=split,system=name,reference=base,difference=delta.sum()*600/secs,low=lo,high=hi))
write("test.csv",[r for r in out if r["condition"]=="clean"])
write("conditions.csv",out)
write("paired.csv",effects)
write("shuffled.csv",details)
for r in out:
    if r["condition"]=="clean":
        print("{split} {system} {n} {cut} {fp:.1f} {fn:.1f} {cpm:.2f} [{low:.2f},{high:.2f}]".format(**r))
for split in sets:
    for cond in plan["conditions"]:
        print(split,cond,*[next(("%.2f"%r["cpm"] for r in out if r["split"]==split and r["system"]==s and r["condition"]==cond),"-") for s in ("early","cutback+early","audio","text","late")])
for r in effects: print("{split} {system} - {reference} {difference:.2f} [{low:.2f},{high:.2f}]".format(**r))
write("tables_time.csv",[dict(stage="summarize",elapsed_s=time.perf_counter()-start,peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,audio_s=secs)])


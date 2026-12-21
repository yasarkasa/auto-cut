"""One sealed MECRA 4 evaluation. There is no model optimization in this module."""
import time
START=time.perf_counter()
import json
import sys
import subprocess
from pathlib import Path
from datetime import datetime,timezone
import joblib
import numpy as np
from scipy.special import expit

from heldout_data import D,R,P,CFG,EP,blind,timer
from heldout_aux import check,AUX,PARAMS
from dev_data import DATA,rows,dump,csv_out
from freeze_dev import DEST,FROZEN,digest
from v2_core import SEEDS,V1,matrix,transform
from build_units import Cuts, removed, TICKS, outcome
from robustness_dev import ALTS,REPS,logit_parts,shuffled_indices
from features_v2 import alternative
from features import recordings

CONDITIONS=("clean","text_missing","text_small_asr","text_plain_whisper","audio_noise_10db","text_shuffled")
LOCK=R/"opened.json"


def label_once(units,cb):
    edits=rows(DATA/"edits"/f"{EP}.jsonl")
    cuts={sp:Cuts(removed(edits,CFG["final"],source,round(CFG["raw_seconds"][sp]*TICKS)))
          for sp,source in CFG["sources"].items()}
    labeled=[]
    for r in units:
        a,b=(round(r[k]*TICKS) for k in ("src_start_s","src_end_s"))
        y,ambig,content=outcome(a,b,cuts[r["speaker"]])
        labeled.append(dict(r,label=y,ambiguous=ambig,in_content_cut=content))
    dump(D/"units_all.jsonl",labeled)
    dump(D/"units_residual.jsonl",(r for r,c in zip(labeled,cb) if c==0))
    usable=np.array([r["label"] in (0,1) for r in labeled])
    assert all((r["label"] is not None)+r["ambiguous"]+r["in_content_cut"]==1 for r in labeled)
    csv_out(R/"counts.csv",[dict(episode=EP,units=len(labeled),ambiguous=sum(r["ambiguous"] for r in labeled),
          in_content_cut=sum(r["in_content_cut"] for r in labeled),scored=int(usable.sum()),
          residual=int((usable & (cb==0)).sum()),cutback_evidence=CFG["roughcut_evidence"])])
    return usable


def inputs(n):
    sizes={"audio_pros":10,"audio_ssl":1024,"text_lex":4,"text_bert":768}
    def load(folder,k):
        a=np.load(folder/f"{k}.npy",mmap_mode="r")
        assert a.shape==(n,sizes[k]) and np.isfinite(a).all()
        return a
    clean={k:load(D,k) for k in sizes}
    alt={name:{k:load(D/folder,k) for k in sizes if k.startswith("audio" if folder=="noise" else "text")}
         for name,folder in ALTS.items()}
    return clean,alt


def compute(seed,clean,alt,cb,perm):
    base=joblib.load(DEST/f"seed_{seed}.joblib")
    models={**base["models"],**joblib.load(AUX/f"seed_{seed}.joblib")}
    assert base["seed"]==seed and base["version"]=="v1"
    x=base["transforms"]
    mask=np.ones(len(cb),bool)
    z=transform(x,clean,None,mask)
    test={"clean":z}
    for cond,f in alt.items():
        test[cond]={**z,**transform(x,f,None,mask)}
    scores={cond:{} for cond in CONDITIONS}
    for name,keys in V1.items():
        m=models[name]
        assert m["blocks"]==keys
        model,t=m["model"],m["threshold"]
        for cond,h in test.items():
            prob=model.predict_proba(matrix(h,keys))[:,1]
            scores[cond][name]=(np.clip(prob,1e-10,1-1e-10)[None,:],t)
        a,l=logit_parts(model,keys,z)
        assert np.allclose(expit(a+l),scores["clean"][name][0][0],atol=1e-9,rtol=0)
        scores["text_shuffled"][name]=(expit(a[None,:]+l[perm]),t)
    meta=models["late"]["model"]
    for cond in (*test,"text_shuffled"):
        p=expit(meta.intercept_[0]+sum(w*scores[cond][k][0] for w,k in zip(meta.coef_[0],("audio","text"))))
        scores[cond]["late"]=(p,models["late"]["threshold"])
    for name in ("audio","early","late","early_no_bert"):
        scores["text_missing"][name]=scores["clean"]["audio"]
    for cond,run in scores.items():
        prob,t=run["early"]
        run["cutback+early"]=(np.maximum(cb[None,:],prob),t)
        assert np.array_equal(run["cutback+early"][0]>=t,(prob>=t)|(cb==1))
    return scores


def save(ids,name,cond,seed,prob,t):
    assert np.isfinite(prob).all() and prob.shape[-1]==len(ids) and 0<=t<=1
    if cond=="text_shuffled":
        assert len(prob)==REPS
        # Replicate zero is the CLI audit sample. All 100 are scored as a distribution.
        np.savez_compressed(P/"shuffles"/f"{name}_{seed}.npz",
                            score=prob,threshold=t,pred=(prob>=t).astype(np.uint8))
    mods=["audio"] if name in ("audio","rule_dur","cutback") or cond=="text_missing" else (
         ["text"] if name in ("text","text_lex_only","rule_filler") else ["audio","text"])
    dump(P/cond/f"{name}_{cond}_{seed}.jsonl",
         (dict(cand_id=cid,system_id=name,condition_id=cond,modalities=mods,seed=seed,
               score=float(p),threshold=float(t),pred=int(p>=t)) for cid,p in zip(ids,prob[0],strict=True)))


def rules(data,clean,alt,cb,perm,settings):
    ids=[r["cand_id"] for r in data]
    base_filler=np.load(D/"rule_filler.npy")
    for cond in CONDITIONS:
        x=alt.get(cond,{}).get("audio_pros",clean["audio_pros"])
        dur=(x[:,0]<=settings["dur_max_s"]) & (x[:,1]<=settings["rms_max"])
        filler=base_filler.copy()
        if cond in ("text_plain_whisper","text_small_asr"):
            j=0
            for key,g in recordings(data):
                aligned=list(alternative(key,g,ALTS[cond]))
                for i,(_,flags,w) in enumerate(aligned):
                    first=bool(w and i+1<len(g) and aligned[i+1][2]==w)
                    filler[j]=flags[0] or flags[3] or first
                    j+=1
        for k,p in (("cutback",cb),("rule_dur",dur),("rule_filler",filler)):
            if cond=="text_missing" and k=="rule_filler":
                continue
            z=p[perm] if cond=="text_shuffled" and k=="rule_filler" else (
              np.broadcast_to(p,(REPS,len(p))) if cond=="text_shuffled" else p[None,:])
            save(ids,k,cond,0,z,.5)


def main():
    spec=check()
    data=blind()
    ids=[r["cand_id"] for r in data]
    assert ids==json.loads((D/"cand_ids.json").read_text())
    clean,alt=inputs(len(ids))
    pred=[r for r in rows(Path("results/predictions/cutback_clean_0.jsonl")) if r["cand_id"].startswith(EP+"_")]
    assert [r["cand_id"] for r in pred]==ids
    cb=np.array([r["pred"] for r in pred])
    assert set(cb)=={0,1} and CFG["roughcut"]!=CFG["final"]
    for name in (*CONDITIONS,"shuffles"):
        (P/name).mkdir(exist_ok=True,parents=True)
    assert not any(P.glob("*/*.jsonl")) and not (D/"units_all.jsonl").exists()
    assert subprocess.check_output(["git","rev-parse","pre-test-freeze"],text=True).strip()==spec["tag"]
    plan=dict(opened=datetime.now(timezone.utc).isoformat(),tag=spec["tag"],
              base=digest(FROZEN),auxiliary=digest(PARAMS),boot=2000,shuffle_draws=REPS,
              cli_shuffle=0,seeds=list(SEEDS),conditions=CONDITIONS,
              code={str(p):digest(p) for p in Path("scripts").glob("heldout_*.py")})
    with LOCK.open("x") as lock:
        json.dump(plan,lock,indent=2)
    eligible=label_once(data,cb)
    timer("labels",START)
    kind=np.array([r["kind"] for r in data])
    perm=np.tile(np.arange(len(ids),dtype=np.int32),(REPS,1))
    target=np.flatnonzero(eligible)
    perm[:,target]=target[shuffled_indices(np.full(len(target),EP),kind[target])]
    np.save(P/"shuffles"/"permutations.npy",perm)
    assert np.array_equal(np.sort(perm,axis=1),np.tile(np.arange(len(ids)),(REPS,1)))
    started=time.perf_counter()
    rules(data,clean,alt,cb,perm,spec["rule_dur"])
    for seed in SEEDS:
        scores=compute(seed,clean,alt,cb,perm)
        for cond,systems in scores.items():
            for name,(p,t) in systems.items():
                save(ids,name,cond,seed,p,t)
        del scores
        print("finished seed",seed,flush=True)
    assert len(list((P/"clean").glob("*.jsonl")))==43
    check()
    hashes={str(p):digest(p) for p in [D/"units_all.jsonl",D/"units_residual.jsonl",*sorted(P.glob("*/*"))]}
    (R/"predictions.sha256.json").write_text(json.dumps(hashes,indent=1))
    timer("inference_all_conditions",started)


if __name__=="__main__":
    main()


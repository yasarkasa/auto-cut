"""Single v2 trial. Same episode folds, grid, tie-breaking, late model and cut rules as v1."""
import json
import time
from itertools import combinations
import numpy as np
from sklearn.linear_model import LogisticRegression
from dev_data import DEV, EPS, FEAT, csv_out, dump, rows, clean
from train_eval import fit_predict, choose_threshold, select, tune_rule, TRIALS, SEEDS
from v2_core import ROOT, V2 as BLOCKS, fit_blocks, transform, runtime

LOG, PRED = ROOT/"dev", ROOT/"predictions"


def grid_predictions(features, y, train, val, seed, words, ep, chosen=None):
    blocks,x = fit_blocks(features,train,words,ep,y[train],seed)
    z = transform(blocks,features,words,val)
    matrices = {k:(x[k],z[k]) for k in x}
    scores = {}
    for name, keys in BLOCKS.items():
        x,z = [np.column_stack([matrices[key][j] for key in keys]).astype(np.float64)
               for j in (0,1)]
        cs = TRIALS if chosen is None else [chosen[name][1]]
        scores[name] = {c:fit_predict(x,y[train],z,c) for c in cs}
    return scores


def export(name, seed, units, scores, thresholds, modalities):
    def predictions():
        for r, p, t in zip(units,scores,thresholds,strict=True):
            if not np.isfinite(p) or not np.isfinite(t):
                raise ValueError((name, r["cand_id"]))
            yield dict(cand_id=r["cand_id"], system_id=name, modalities=modalities,
                       condition_id="clean",seed=seed,score=float(p),threshold=float(t),pred=int(p>=t))
    dump(PRED/f"{name}_clean_{seed}.jsonl", predictions())


def main():
    start = time.perf_counter()
    LOG.mkdir(parents=True,exist_ok=True)
    records = rows(DEV/"units_dev.jsonl")
    if [r["cand_id"] for r in records]!=json.loads((FEAT/"cand_ids.json").read_text()):
        raise ValueError("ID mismatch")
    if any(r["episode"] not in EPS or r["split"]!="dev" for r in records):
        raise ValueError("Development data only")
    ids = [i for i,r in enumerate(records) if r["label"] in (0,1)
           and not r["ambiguous"] and not r["in_content_cut"]]
    units = [records[i] for i in ids]
    ep = np.array([r["episode"] for r in units])
    y = np.array([r["label"] for r in units])
    baseline = {p["cand_id"]:p["pred"] for p in rows(PRED/"cutback_clean_0.jsonl")}
    if any(not cid.startswith(("mecra1_", "mecra2_")) for cid in baseline):
        raise ValueError("Invalid comparison scope")
    compare = np.isin(ep,EPS[:2])
    compared = [r for r in units if r["episode"] in EPS[:2]]
    cb = np.array([baseline[r["cand_id"]] for r in compared])
    cols = json.loads((FEAT/"columns.json").read_text())
    features = {k:np.load(FEAT/f"{k}.npy",mmap_mode="r")[ids] for k in cols}
    if cols["audio_pros"][:2] != ["duration", "rms"]:
        raise ValueError("Prosody column mismatch")
    words = np.array([clean(r["text"]) for r in units])
    features.update(text_token=np.load(FEAT/"v2/clean/text_token.npy",mmap_mode="r")[ids],text_target=None)
    pros = features["audio_pros"]
    filler = np.load(FEAT/"rule_filler.npy")[ids]
    export("rule_filler",0,units,filler,np.full(len(y),.5),["text"])
    dur = np.full(len(y),np.nan)
    params, rules, audit = [], [], []
    for hold in EPS:
        train, val = ep!=hold, ep==hold
        errors, dt, rt = tune_rule(pros[train],y[train])
        dur[val] = (pros[val,0]<=dt) & (pros[val,1]<=rt)
        rules.append(dict(held_out=hold, train="|".join(sorted(set(ep[train]))),
                          dur_max_s=dt,rms_max=rt,train_errors=errors))
    export("rule_dur",0,units,dur,np.full(len(y),.5),["audio"])
    csv_out(LOG/"rule_dur.csv",rules)

    for seed in SEEDS:
        # Each singleton fit can be reused in two different inner folds.
        # Transformations and model parameters depend exclusively on that singleton.
        inner = {}
        for src in EPS:
            train = ep==src
            scores = grid_predictions(features,y,train,~train,seed,words,ep)
            for dst in EPS:
                if src!=dst:
                    mask = ep[~train]==dst
                    inner[src,dst] = {k:{c:v[mask] for c,v in g.items()} for k,g in scores.items()}
        names = [*BLOCKS,"late"]
        prob = {k:np.full(len(y),np.nan) for k in names}
        thresholds = {k:np.full(len(y),np.nan) for k in names}
        for a,b in combinations(EPS,2):
            hold, = set(EPS)-{a,b}
            train, val = ep!=hold, ep==hold
            order = np.r_[np.flatnonzero(ep==a),np.flatnonzero(ep==b)]
            if set(ep[order]) != {a,b} or np.any(val[order]):
                raise ValueError("Fold overlap")
            # Score a with models trained solely on b, and vice versa.
            grid = {k:{c:np.r_[inner[b,a][k][c],inner[a,b][k][c]] for c in TRIALS} for k in BLOCKS}
            chosen = {k:select(grid[k],y[order]) for k in BLOCKS}
            for k,options in grid.items():
                for c,s in options.items():
                    n,t = choose_threshold(s,y[order])
                    audit.append(dict(seed=seed,held_out=hold,system=k,C=c,threshold=t,
                                      inner_errors=n,selected=c==chosen[k][1]))
            outer = grid_predictions(features,y,train,val,seed,words,ep,chosen)
            for k,(_,c,t) in chosen.items():
                prob[k][val] = outer[k][c]
                thresholds[k][val] = t
            # The combiner sees only cross-fitted probabilities of the two training
            # episodes. Its in-training cutoff is estimated on those same meta rows.
            stack = np.column_stack([grid[k][chosen[k][1]] for k in ("audio","text")])
            target = np.column_stack([prob[k][val] for k in ("audio","text")])
            meta = LogisticRegression(C=1.,solver="lbfgs",max_iter=1000,tol=1e-7)
            meta.fit(stack,y[order])
            err,t = choose_threshold(meta.predict_proba(stack)[:,1],y[order])
            prob["late"][val] = np.clip(meta.predict_proba(target)[:,1],1e-10,1-1e-10)
            thresholds["late"][val] = t
            chosen["late"] = (err,1.,t)
            for k,(n,c,t) in chosen.items():
                params.append(dict(seed=seed,held_out=hold,train=f"{a}|{b}",system=k,
                                   C=c,threshold=t,training_errors=n,n_train=int(train.sum()),
                                   n_held=int(val.sum()),cutoff_source="stack_train" if k=="late" else "inner_oof"))
            print("held out", hold, "seed", seed, flush=True)
        for k in names:
            modalities = ["audio"] if k=="audio" else ["text"] if k.startswith("text") else ["audio","text"]
            export(k,seed,units,prob[k],thresholds[k],modalities)
        combined = np.maximum(cb,prob["early"][compare])
        export("cutback+early",seed,compared,combined,thresholds["early"][compare],["audio","text"])
    csv_out(LOG/"fold_choices.csv",params)
    csv_out(LOG/"inner_search.csv",audit)
    runtime("train_eval",start)


if __name__=="__main__":
    main()


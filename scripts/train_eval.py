"""Outer leave-one-episode-out predictions. Tuning never sees the held episode."""
import json
import time
from itertools import combinations
from pathlib import Path

import numpy as np
from sklearn.decomposition import PCA
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

from dev_data import DEV, EPS, FEAT, PRED, csv_out, dump, rows, runtime

TRIALS = (0.0001, 0.001, 0.01, 0.1, 1., 10.)
SEEDS = range(5)
LOG = Path("results/dev")
BLOCKS = dict(audio=("audio_ssl","audio_pros"), text=("text_bert","text_lex"),
              early=("audio_ssl","audio_pros","text_bert","text_lex"),
              early_no_ssl=("audio_pros","text_bert","text_lex"),
              early_no_bert=("audio_ssl","audio_pros","text_lex"),
              text_lex_only=("text_lex",))


def fit_predict(train, y, val, c):
    clf = LogisticRegression(C=c, penalty="l2", solver="lbfgs", max_iter=1000, tol=1e-7)
    clf.fit(train, y)
    return np.clip(clf.predict_proba(val)[:,1], 1e-10, 1-1e-10)


def choose_threshold(scores, y):
    """Minimize FP+FN, equivalent to corrections/10 min on a fixed training pool.

    Examine only distinct decision boundaries. Break ties in favor of fewer cuts.
    """
    order = np.argsort(-scores, kind="stable")
    s, labels = scores[order], y[order].astype(int)
    ends = np.flatnonzero(np.r_[s[1:]!=s[:-1], True])
    mistakes = labels.sum() + np.r_[0, np.cumsum(1-2*labels)[ends]]
    best = int(np.argmin(mistakes))
    return int(mistakes[best]), float(s[ends[best-1]]) if best else 1.0


def select(grid, y):
    choices = []
    for c in TRIALS:
        errors, t = choose_threshold(grid[c],y)
        choices.append((errors,c,t))
    return min(choices)


def transforms(features, train, val, seed):
    result = {}
    for name, full in features.items():
        scaler = StandardScaler().fit(full[train])
        x = scaler.transform(full[train])
        z = scaler.transform(full[val])
        if name in ("audio_ssl","text_bert"):
            pca = PCA(n_components=128, svd_solver="randomized", iterated_power=4,
                      random_state=seed).fit(x)
            x, z = pca.transform(x), pca.transform(z)
            # Keep the scale of handcrafted variables comparable to projected axes.
            scale = StandardScaler().fit(x)
            x, z = scale.transform(x), scale.transform(z)
        result[name] = (x,z)
    return result


def grid_predictions(features, y, train, val, seed, chosen=None):
    matrices = transforms(features,train,val,seed)
    scores = {}
    for name, keys in BLOCKS.items():
        x,z = [np.column_stack([matrices[key][j] for key in keys]).astype(np.float64)
               for j in (0,1)]
        cs = TRIALS if chosen is None else [chosen[name][1]]
        scores[name] = {c:fit_predict(x,y[train],z,c) for c in cs}
    return scores


def tune_rule(pros, y):
    """Train both cutoffs on the two outer training episodes only."""
    d, rms = pros[:,0], pros[:,1]
    best = (int(y.sum()), 0., 0.)
    q = np.linspace(.025,1,40)
    for dt in np.unique(np.quantile(d,q)):
        short = d<=dt
        for rt in np.unique(np.quantile(rms,q)):
            errs = int(np.count_nonzero((short & (rms<=rt))!=y))
            best = min(best,(errs,float(dt),float(rt)))
    return best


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
            scores = grid_predictions(features,y,train,~train,seed)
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
            outer = grid_predictions(features,y,train,val,seed,chosen)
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


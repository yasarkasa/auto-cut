"""Materialize the requested non-primary systems from pre-test dev choices only."""
import time
start=time.perf_counter()
import csv
import json
import subprocess
from statistics import median
from pathlib import Path
import joblib
import numpy as np
from heldout_data import R,timer
from dev_data import rows, EPS
from freeze_dev import verify, digest, DEST, FROZEN
from v2_core import V1, SEEDS, choices, fit_model, matrix, load_dev, transform

TAG="pre-test-freeze"
AUX=R/"auxiliary"
DEV=Path("results/v1")
PARAMS=R/"auxiliary.json"


def check():
    release=verify()
    info=json.loads(PARAMS.read_text())
    assert digest(PARAMS)==PARAMS.with_suffix(".sha256").read_text().split()[0]
    assert info["base_sha256"]==digest(FROZEN) and release["version"]=="v1"
    for path,sha in info["hashes"].items():
        assert digest(Path(path))==sha
    return info


def main():
    assert not PARAMS.exists() and not (R/"opened.json").exists()
    release=verify()
    tag=subprocess.check_output(["git","rev-parse",TAG],text=True).strip()
    assert tag=="dbd2af59f01cb1e67b6176879f28f6949dce1fa5"
    assert release["version"]=="v1"
    AUX.mkdir(parents=True,exist_ok=True)
    units,_,keys,ep,y,features=load_dev("v1")
    assert len(y)==release["n_train"] and set(ep)==set(EPS)
    params=choices("v1")
    rules=list(csv.DictReader((DEV/"dev/rule_dur.csv").read_text().splitlines()))
    dur={k:median(float(r[k]) for r in rules) for k in ("dur_max_s","rms_max")}
    spec=dict(tag=tag,base_sha256=digest(FROZEN),seeds=list(SEEDS),train=list(EPS),
              rule_dur=dur,rule_filler="fixed v1",selection="median of dev folds by seed",
              late="C=1, OOF audio/text probabilities from dev123",settings={},hashes={})
    for seed in SEEDS:
        base=joblib.load(DEST/f"seed_{seed}.joblib")
        x=transform(base["transforms"],features,keys,np.ones(len(units),bool))
        probs=[]
        for name in ("audio","text"):
            pred=rows(DEV/f"predictions/{name}_clean_{seed}.jsonl")
            assert [r["cand_id"] for r in pred]==[r["cand_id"] for r in units]
            probs.append([r["score"] for r in pred])
        extra={}
        for name in ("early_no_ssl","early_no_bert","text_lex_only","late"):
            cs,ts=zip(*(params[name,seed,k] for k in EPS))
            c,t=median(cs),median(ts)
            inp=np.column_stack(probs) if name=="late" else matrix(x,V1[name])
            extra[name]=dict(model=fit_model(inp,y,c),threshold=t,blocks=V1.get(name,()))
            spec["settings"].setdefault(name,[]).append(dict(C=c,threshold=t))
        file=AUX/f"seed_{seed}.joblib"
        joblib.dump(extra,file)
        spec["hashes"][str(file)]=digest(file)
    PARAMS.write_text(json.dumps(spec,indent=2)+"\n")
    PARAMS.with_suffix(".sha256").write_text(digest(PARAMS)+"  "+str(PARAMS)+"\n")
    assert check()==spec
    timer("dev_aux_fit",start,seconds=sum(json.loads(Path("data/derived/dev/durations.json").read_text()).values()))
    print(PARAMS.with_suffix(".sha256").read_text())


if __name__=="__main__":
    main()


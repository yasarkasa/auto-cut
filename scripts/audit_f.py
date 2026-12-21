"""Independent dev CLI verification of F point estimates, including one shuffle replay."""
import csv
import json
import subprocess
import os
import statistics
from collections import defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from dev_data import DEV, EPS, csv_out, dump
from freeze_dev import verify
from robustness_dev import DEST, PRED


def run(cmd):
    proc=subprocess.run(["python3",*cmd],capture_output=True,text=True,check=True,
                        env=dict(os.environ,PYTHONDONTWRITEBYTECODE="1"))
    print(proc.stdout,end="",flush=True)


def main():
    verify()
    audit=[]
    targets=list(csv.DictReader((DEST/"runs.csv").read_text().splitlines()))
    with TemporaryDirectory() as temp:
        scratch=Path(temp)
        ids=json.loads((PRED/"cand_ids.json").read_text())
        for name in ("text_missing","text_small_asr","text_plain_whisper","audio_noise_10db","text_shuffled"):
            files=list(sorted(PRED.glob(f"*_{name}_*.jsonl")))
            if name=="text_shuffled":
                # Replay the first of 100 stored permutations via the unmodified CLI.
                for p in sorted(PRED.glob("*_text_shuffled_*.npz")):
                    path=scratch/(p.stem+".jsonl")
                    system, seed=p.stem.split("_text_shuffled_")
                    with np.load(p) as d:
                        dump(path,(dict(cand_id=ids[j],score=float(score),pred=int(pred),threshold=float(t),
                                        system_id=system,condition_id=name,seed=int(seed))
                            for j,score,pred,t in zip(d["rows"],d["score"][0],d["pred"][0],d["threshold"],strict=True)))
                    files.append(path)
            assert files
            run(["evaluation/check_leakage.py","--candidates",str(DEV/"units_dev.jsonl"),
                 "--feature-columns","results/v1/columns.json","--pred",*map(str,files)])
            for scope,filename in [("dev123","units_dev"),("mecra2","units_all_mecra2")]:
                paths=[str(p) for p in files if scope!="dev123" or not p.name.startswith("cutback")]
                # Only the point estimate is compared. Discard scratch bootstrap columns.
                run(["evaluation/score.py","--split","dev","--candidates",str(DEV/f"{filename}.jsonl"),
                     "--durations",str(DEV/"durations.json"),"--pred",*paths,"--boot","1","--out",temp])
                actual={(r["system"],r["seed"]):float(r["corrections_per_10min"])
                        for r in csv.DictReader((scratch/"scores_dev.csv").read_text().splitlines())}
                wanted={(r["system"],r["seed"]):float(r["cpm"]) for r in targets if r["scope"]==scope
                        and r["subset"]=="all" and r["condition"]==name and r["repeat"]=="0"}
                assert actual.keys()==wanted.keys()
                delta=max(abs(actual[k]-wanted[k]) for k in actual)
                assert delta<1e-9
                audit.append(dict(scope=scope,condition=name,repeat=0,runs=len(actual),max_abs_diff=delta))
    csv_out(DEST/"cli_validation.csv",audit)
    verify()


if __name__=="__main__":
    main()


"""One CLI batch per population and condition. No evaluation package imports."""
import csv
import json
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from heldout_data import D,R,P,timer
from freeze_dev import digest
from dev_data import csv_out

def cli(stage,args):
    t=time.perf_counter()
    p=subprocess.run(["/usr/bin/time","-l","python3",*map(str,args)],capture_output=True,text=True)
    (R/"logs"/(stage+".log")).write_text(json.dumps(p.args)+"\n"+p.stdout+p.stderr)
    print(stage,p.stdout.strip(),flush=True)
    p.check_returncode()
    peak=max([int(s.split()[0]) for s in p.stderr.splitlines() if "maximum resident set size" in s] or [0])
    timer(stage,t,extra_rss=peak)

def score(pair):
    kind,cond=pair
    cli("score_"+kind+"_"+cond,["evaluation/score.py","--split","test","--candidates",D/f"units_{kind}.jsonl",
        "--durations","configs/episode_durations.json","--pred",P/cond/"*.jsonl","--out",R/"eval"/kind/cond,
        "--reference",f"cutback|{cond}|seed0","--boot","2000","--seed","0"])

def leak(cond):
    cli("leakage_"+cond,["evaluation/check_leakage.py","--candidates",D/"units_all.jsonl",
        "--feature-columns","results/v1/columns.json","--pred",P/cond/"*.jsonl"])

def main():
    plan=json.loads((R/"opened.json").read_text())
    for path,sha in {**plan["code"],**json.loads((R/"predictions.sha256.json").read_text())}.items():
        assert digest(Path(path))==sha
    with (R/"scoring_started.json").open("x") as w:
        json.dump(dict(conditions=plan["conditions"],boot=2000,seed=0),w)
    kinds=("all","residual")
    conds=plan["conditions"]
    with ThreadPoolExecutor(max_workers=10) as pool:
        scored=[pool.submit(score,(kind,cond)) for cond in conds for kind in kinds]
        for cond in conds:
            leak(cond)
        for j in scored:
            j.result()
    for kind in kinds:
        out=R/"eval"/kind
        rs=[]
        for cond in conds:
            with (out/cond/"scores_test.csv").open() as f:
                rs.extend(csv.DictReader(f))
        assert len(rs)==len(list(P.glob("*/*.jsonl")))
        csv_out(out/"scores_test.csv",rs)

if __name__=="__main__":
    main()


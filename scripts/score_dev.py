"""Use the independent CLI only. Explicit cohort paths prevent accidental test loading."""
import csv
import json
import os
import shlex
import statistics as st
import subprocess
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from dev_data import DEV, FEAT, PRED, EPS, csv_out, runtime

ROOT = Path("results/eval/dev")
SCOPES = {
    "mecra2": "units_all_mecra2",
    "mecra2_residual": "units_residual_mecra2",
    "mecra12": "units_all",
    "mecra12_residual": "units_residual",
    "mecra1": "units_all_mecra1",
    "mecra1_residual": "units_residual_mecra1",
    "dev123": "units_dev",
}


def cli(args, path):
    result = subprocess.run(args, text=True, capture_output=True,
                            env=dict(os.environ,PYTHONDONTWRITEBYTECODE="1"))
    path.write_text(shlex.join(args)+"\n"+result.stdout+result.stderr)
    print(result.stdout+result.stderr, end="", flush=True)
    result.check_returncode()


def score(scope):
    location = ROOT/scope
    location.mkdir(exist_ok=True)
    paths = [str(PRED/"*.jsonl")]
    ref = "cutback|clean|seed0"
    if scope=="dev123":
        paths = [str(p) for p in sorted(PRED.glob("*.jsonl")) if not p.name.startswith("cutback")]
        ref = "audio|clean|seed0"
    cmd = ["python3","evaluation/score.py","--split","dev",
           "--candidates",str(DEV/(SCOPES[scope]+".jsonl")),
           "--durations",str(DEV/"durations.json"),"--pred",*paths,
           "--out",str(location),"--boot","2000","--seed","0","--reference",ref]
    cli(cmd,location/"score.log")


def aggregate():
    report, changes = [], []
    for scope in SCOPES:
        dest = ROOT/scope
        meta = json.loads((dest/"scores_dev.meta.json").read_text())
        expected = set(EPS) if scope=="dev123" else (
            set(EPS[:2]) if "mecra12" in scope else {scope.split("_")[0]})
        if set(meta["episodes"]) != expected:
            raise ValueError(scope)
        groups = defaultdict(list)
        for row in csv.DictReader((dest/"scores_dev.csv").read_text().splitlines()):
            groups[row["system"]].append(row)
        if scope=="dev123" and any(k.startswith("cutback") for k in groups):
            raise ValueError("MECRA 3 baseline not allowed")
        if len(groups)!=(9 if scope=="dev123" else 11):
            raise ValueError((scope,list(groups)))
        for system, runs in groups.items():
            scores = [float(r["corrections_per_10min"]) for r in runs]
            seeds = 1 if system in ("cutback","rule_dur","rule_filler") else 5
            if sorted(int(r["seed"]) for r in runs)!=list(range(seeds)):
                raise ValueError((scope,system))
            result = dict(scope=scope,system=system,seeds=len(runs),n=int(runs[0]["n"]),
                          cpm=round(st.mean(scores),5),seed_sd=round(st.pstdev(scores),5))
            for k in ("restore","recut","f1_pos","auc","balanced_accuracy"):
                result[k] = round(st.mean(float(r[k]) for r in runs),5)
            report.append(result)
        if "cutback" in groups:
            base = groups["cutback"][0]
            for r in groups["cutback+early"]:
                changes.append(dict(scope=scope,seed=r["seed"],
                    extra_false_cuts=int(r["restore"])-int(base["restore"]),
                    recovered_cuts=int(base["recut"])-int(r["recut"]),
                    delta_cpm=round(float(r["corrections_per_10min"])-float(base["corrections_per_10min"]),6),
                    ci_low=r["diff_cpm_ci_low"],ci_high=r["diff_cpm_ci_high"],mcnemar_p=r["mcnemar_p"]))
    csv_out(ROOT/"systems.csv",report)
    csv_out(ROOT/"incremental.csv",changes)
    by_id = {(r["scope"],r["system"]):r for r in report}
    impacts = []
    for scope in SCOPES:
        if scope=="dev123":
            continue
        ref = by_id[scope, "cutback"]
        combo = by_id[scope, "cutback+early"]
        diff = ref["cpm"] - combo["cpm"]
        intervals = [r for r in changes if r["scope"]==scope]
        assert len(intervals)==5
        impacts.append(dict(scope=scope,n=ref["n"],cutback_cpm=ref["cpm"],combined_cpm=combo["cpm"],
            saved_per_10min=round(diff,4),improvement_pct=round(100*diff/ref["cpm"],2),
            recovered=round(ref["recut"]-combo["recut"],2),
            added_errors=round(combo["restore"]-ref["restore"],2),
            net_saved=round(ref["recut"]+ref["restore"]-combo["recut"]-combo["restore"],2),
            paired_ci_below_zero=sum(float(r["ci_high"])<0 for r in intervals)))
    csv_out(ROOT/"impact.csv",impacts)
    compact = []
    for system in sorted(k for s,k in by_id if s=="mecra2"):
        r = {"system":system}
        for scope in SCOPES:
            val = by_id.get((scope,system))
            r[scope] = round(val["cpm"],2) if val else None
        compact.append(r)
    csv_out(ROOT/"comparison.csv", compact)


def main():
    start = time.perf_counter()
    ROOT.mkdir(exist_ok=True,parents=True)
    cli(["python3","evaluation/check_leakage.py","--candidates",str(DEV/"units_dev.jsonl"),
         "--feature-columns",str(FEAT/"columns.json"),"--pred",str(PRED/"*.jsonl")],
        ROOT/"check_leakage.log")
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(score,SCOPES))
    aggregate()
    runtime("score_dev",start)


if __name__=="__main__":
    main()


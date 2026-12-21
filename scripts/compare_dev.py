"""Check the frozen manifest and prepare compact development result tables."""
import csv
import json
from pathlib import Path

import numpy as np

from dev_data import DEV, EPS, rows, csv_out
from freeze_dev import verify, digest, FROZEN
from v2_core import SEEDS, choices, V1

R=Path("results")
F=R/"robustness"


def table(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def compare():
    config = verify()
    all_results = {}
    for v in ("v1","v2"):
        for r in table(R/v/"eval/systems.csv"):
            all_results[v,r["scope"],r["system"]]=float(r["cpm"])
    out=[]
    for system in ("early","audio","text","late","early_no_ssl","early_no_bert",
                   "text_lex_only","cutback","cutback+early","rule_dur","rule_filler"):
        row = dict(system=system)
        for scope in ("dev123","mecra2","mecra2_residual","mecra12","mecra12_residual"):
            for v in ("v1","v2"):
                val=all_results.get((v,scope,system))
                row[f"{scope}_{v}"]=round(val,2) if val is not None else None
        out.append(row)
    csv_out(R/"version_comparison.csv",out)
    params=choices(config["version"])
    for k,vals in config["models"].items():
        for seed in SEEDS:
            c,t = np.median([params[k,seed,ep] for ep in EPS],axis=0)
            assert vals["threshold"][seed]==t and vals["C"][seed]==c
    assert config["version"]==min(config["dev123_cpm"],key=config["dev123_cpm"].get)
    assert all(abs(all_results[v,"dev123","early"]-config["dev123_cpm"][v])<1e-5 for v in ("v1","v2"))
    checks=table(F/"validation.csv")
    assert all(float(x["max_clean_diff"])<1e-6 and x["clean_decisions_match"]=="True"
               and x["audio_fallback"]=="True" and int(x["shuffles"])==100 for x in checks)
    assert len(checks)==len(SEEDS)
    keys=json.loads((F/"predictions/cand_ids.json").read_text())
    dev=[u for u in rows(DEV/"units_dev.jsonl") if u["label"] in (0,1) and
         not u["ambiguous"] and not u["in_content_cut"]]
    assert [r["cand_id"] for r in dev]==keys
    perms=np.load(F/"predictions/permutations.npy")
    labels=np.array([r["episode"]+"_"+r["kind"] for r in dev])
    assert perms.shape==(100,len(keys))
    assert np.all(labels[perms]==labels) and np.all(perms!=np.arange(len(keys)))
    assert np.all(np.sort(perms,axis=1)==np.arange(len(keys)))
    for path in (F/"predictions").glob("*_text_shuffled_*.npz"):
        with np.load(path) as data:
            assert (data["pred"]==(data["score"]>=data["threshold"])).all()
    audit=dict(release=config["version"],sha256=digest(FROZEN),hashes="OK",threshold_medians="OK",
               test_used=False,clean_replay="PASS",permutation_check="PASS",runs=len(table(F/"runs.csv")))
    (F/"audit.json").write_text(json.dumps(audit,indent=2)+"\n")
    print(audit)


if __name__=="__main__":
    compare()


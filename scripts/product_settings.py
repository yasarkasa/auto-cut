"""Post-hoc product settings on the same published deployment candidates.

Use private frozen vote receipts to replay mono decisions. For multitrack,
project the common early cuts onto exactly the same mono candidate intervals.
A unit is predicted cut when >= 50% of its frames are cut. Ignore pauses in
scoring, as for the original mono system. Durations include pauses and joins.
"""
import argparse
import csv
import json
import math
import subprocess
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from autocut.analysis import decide, DENSITY
from autocut.infer import frozen
from autocut.recut import ROOT
from autocut.render import plan
from build_units import Cuts
from dev_data import rows, csv_out, dump

DEPLOY = ROOT/"results/deploy"
PRIVATE = ROOT/"reproduction/product"
SUMMARY = {r["episode"]: r for r in csv.DictReader((DEPLOY/"summary.csv").open())}


def project(edits, population, rate):
    ranges = [(int(e["start_frame"]), int(e["end_frame"])) for e in edits if e["reason"] != "pause"]
    cuts = Cuts(ranges)
    for u in population:
        a, b = [round(u[k]*rate) for k in ("src_start_s", "src_end_s")]
        removed, _ = cuts.overlap(a, b)
        yield removed/(b-a)


def score(ep, decisions):
    dest = PRIVATE/"scores"/ep
    dest.mkdir(exist_ok=True, parents=True)
    source = ROOT/f"data/public/units_{ep}.jsonl"
    population = rows(source)
    pred = dest/"runs.jsonl"
    dump(pred, (dict(cand_id=u["cand_id"], system_id="early", condition_id=key, seed=0,
                     score=s, threshold=.5, pred=int(s >= .5))
                for key, (edits, rate) in decisions.items()
                for u, s in zip(population, project(edits, population, rate), strict=True)))
    subprocess.run([sys.executable, "-B", "evaluation/score.py", "--split", "test",
                    "--candidates", source, "--durations", DEPLOY/f"eval/{ep}/duration.json",
                    "--pred", pred, "--out", dest, "--boot", "2000"], cwd=ROOT, check=True)
    return {r["condition"]: dict(n=int(r["n"]), fp=int(r["restore"]), fn=int(r["recut"]),
              cpm=float(r["corrections_per_10min"]), cut_f1=float(r["f1_pos"]))
            for r in csv.DictReader((dest/"scores_test.csv").open())}


def duration(kept, rate):
    # Mirror render's half-clip limit for both sides of every crossfade.
    frames = [b-a for a,b in kept]
    return (sum(frames)-sum(min(round(rate*.01), a//2, b//2)
                            for a,b in zip(frames, frames[1:])))/rate


def density():
    pause = json.loads((ROOT/"configs/pause.json").read_text())
    thresholds = frozen()["models"]["early"]["threshold"]
    result = []
    for ep, ref in SUMMARY.items():
        cfg = json.loads((DEPLOY/ep/"calisma.json").read_text())
        info = cfg["source"]
        data = rows(DEPLOY/f"private/{ep}/decisions.jsonl")
        population = rows(ROOT/f"data/public/units_{ep}.jsonl")
        assert all(ep+"_"+u["cand_id"] == v["cand_id"] and
                   all(u[k] == v[k] for k in ("src_start_s", "src_end_s"))
                   for u, v in zip(data, population, strict=True))
        scores = np.array([u["seed_scores"] for u in data])
        decisions, lengths = {}, {}
        for key in DENSITY:
            decide(data, scores, thresholds, key)
            edits, kept = plan(data, info, pause)
            decisions[key] = edits, info["rate"]
            lengths[key] = duration(kept, info["rate"])
            assert all((s >= .5) == u["pred"] for u,s in
                       zip(data, project(edits, population, info["rate"]), strict=True))
        metrics = score(ep, decisions)
        for key, minimum in DENSITY.items():
            row = dict(scope="post-hoc product setting", episode=ep, density=key, minimum_votes=minimum,
                       **metrics[key], output_s=lengths[key], editor_s=float(ref["editor_s"]),
                       ratio=lengths[key]/float(ref["editor_s"]))
            if key == "normal":
                for a,b in (("cpm","cpm"),("cut_f1","f1"),("output_s","product_s"),("ratio","ratio")):
                    assert math.isclose(row[a],float(ref[b]),abs_tol=1e-10,rel_tol=0), (a,row,ref)
            result.append(row)
    csv_out(PRIVATE/"density.csv",result)


def multi(folder):
    ep = "mecra4"
    ref = SUMMARY[ep]
    run = folder/"run.json"
    legacy = not run.is_file()
    info = json.loads(((folder/"calisma.json") if legacy else run).read_text())
    assert info["yogunluk" if legacy else "density"] == "normal" and len(info["tracks"]) == 2
    rate = info["source"]["rate"]
    for name in info["files"]:
        if name.endswith(".wav"):
            wav = sf.info(folder/name)
            assert wav.frames == info["output_frames"] and wav.samplerate == rate and wav.channels == 1
    paths = {"mono": DEPLOY/ep/"kesimler.csv",
             "multitrack": folder/("kesimler.csv" if legacy else "cuts.csv")}
    decisions = {}
    for key, path in paths.items():
        with path.open() as stream:
            decisions[key] = list(csv.DictReader(stream)), rate
    metrics = score(ep,decisions)
    assert metrics["mono"]["cpm"] == float(ref["cpm"])
    result = []
    for key, sec in [("mono",float(ref["product_s"])),("multitrack",info["output_seconds"])]:
        result.append(dict(scope="post-hoc",episode=ep,system=key,population="mono deployment units",
                      **metrics[key],output_s=sec,editor_s=float(ref["editor_s"]),ratio=sec/float(ref["editor_s"])))
    csv_out(PRIVATE/"multitrack.csv",result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--multi", type=Path)
    args = parser.parse_args()
    if args.multi:
        multi(args.multi)
    else:
        density()

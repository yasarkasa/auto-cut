"""Per-microphone frozen feature extraction and voting."""
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

from .blocks import units
from .models import NUMBA
from .noise import estimate_input
from .recut import ROOT, call, recut

DENSITY = {"conservative": 4, "normal": 3, "aggressive": 2}


def decide(data, scores, thresholds, density):
    for unit, values in zip(data, scores, strict=True):
        votes = int((values >= thresholds).sum())
        unit.update(score=float(values.mean()), seed_scores=values.tolist(),
                    votes=votes, pred=int(votes >= DENSITY[density]))


def worker(work, stage):
    env = dict(os.environ, HF_HUB_OFFLINE="1", NUMBA_CACHE_DIR=str(NUMBA),
               PYTHONDONTWRITEBYTECODE="1", OMP_NUM_THREADS="3", VECLIB_MAXIMUM_THREADS="4")
    env["PYTHONPATH"] = str(ROOT)
    module = "blocks"
    if stage == "early":
        module = "infer"
        env["PYTHONPATH"] += os.pathsep + str(Path(sys.prefix)/"train-packages")
    cmd = [sys.executable, "-B", "-m", "autocut." + module]
    if stage != "early":
        cmd.append(stage)
    return call([*cmd, str(work)], work, stage, env)[0]


def prepare(source, work, model):
    cached = (work/"asr.json").exists()
    report = recut(source, work, model)
    report["cached"] = cached
    report["contrast_db"] = estimate_input(source)
    return report


def extract(work, report):
    data = units(work)
    if data:
        with ThreadPoolExecutor(max_workers=1) as pool:
            pros = pool.submit(worker, work, "prosody")
            report["records"].extend([worker(work, "bert"), worker(work, "xlsr"), pros.result()])
    return data


def vote(work, report, data, spec, density, audit):
    if data:
        report["records"].append(worker(work, "early"))
        decide(data, np.load(work/"scores.npy"), spec["models"]["early"]["threshold"], density)
    if audit:
        with (work/"decisions.jsonl").open("w") as f:
            for unit in data:
                print(json.dumps(unit, ensure_ascii=False), file=f)

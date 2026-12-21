"""Isolate the development prefix of B2 outputs, before any feature extraction."""
import csv
import json
import re
import time
import unicodedata
import resource
import platform
from collections import Counter
from itertools import islice
from pathlib import Path

DATA = Path("data/derived")
DEV = DATA/"dev"
FEAT = DATA/"features"
OUT = Path("results/data")
PRED = Path("results/predictions/dev")
EPS = ("mecra1", "mecra2", "mecra3")


def clean(word):
    text = unicodedata.normalize("NFC", word).replace("İ","i").replace("I","ı").lower()
    return re.sub(r"^[^\w]+|[^\w]+$", "", text)


def csv_out(path, rows):
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def dump(path, items):
    with path.open("w") as f:
        for r in items:
            print(json.dumps(r, ensure_ascii=False, separators=(",",":")), file=f)


def rows(path):
    with path.open() as f:
        return list(map(json.loads, f))


def runtime(stage, started):
    path = Path("results/resources_de.csv")
    seconds = sum(json.loads((DEV/"durations.json").read_text()).values())
    elapsed = time.perf_counter()-started
    row = dict(stage=stage, audio_s=round(seconds, 3), elapsed_s=round(elapsed, 4),
               rtf=round(elapsed/seconds, 7), peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
               machine=platform.machine(), os=platform.system())
    previous = list(csv.DictReader(path.read_text().splitlines())) if path.exists() else []
    csv_out(path, [r for r in previous if r["stage"]!=stage]+[row])
    print(row, flush=True)


def prepare():
    for d in (DEV, FEAT, PRED, OUT):
        d.mkdir(exist_ok=True, parents=True)
    # B2 writes in episode order. Stop after the last dev unit, before the test suffix.
    with (OUT/"unit_stats.csv").open() as f:
        counts = {r["episode"]:int(r["units"]) for r in islice(csv.DictReader(f), len(EPS))}
    if tuple(counts) != EPS:
        raise ValueError("B2 episode order changed")
    with (DATA/"units.jsonl").open() as f:
        dev = list(map(json.loads, islice(f, sum(counts.values()))))
    if Counter(r["episode"] for r in dev) != counts or any(r["split"]!="dev" for r in dev):
        raise ValueError("Invalid dev subset")
    with Path("configs/episode_durations.json").open() as f:
        durations = json.load(f)
    (DEV/"durations.json").write_text(json.dumps({k:durations[k] for k in EPS}, indent=2)+"\n")
    dump(DEV/"units_dev.jsonl", dev)
    # No MECRA 3 baseline: use only the first two episodes from B2's ordered predictions.
    with (PRED.parent/"cutback_clean_0.jsonl").open() as f:
        baseline = list(map(json.loads, islice(f, sum(counts[k] for k in EPS[:2]))))
    compare = [r for r in dev if r["episode"] in EPS[:2]]
    if [r["cand_id"] for r in baseline] != [r["cand_id"] for r in compare]:
        raise ValueError("B2 prediction order changed")
    dump(PRED/"cutback_clean_0.jsonl", baseline)
    kept = {p["cand_id"] for p in baseline if p["pred"]==0}
    for scope, eps in [("", EPS[:2]), ("_mecra2", EPS[1:2]), ("_mecra1", EPS[:1])]:
        subset = [r for r in compare if r["episode"] in eps]
        dump(DEV/f"units_all{scope}.jsonl", subset)
        dump(DEV/f"units_residual{scope}.jsonl", (r for r in subset if r["cand_id"] in kept))
    total, cut = Counter(), Counter()
    for r in dev:
        if r["kind"]=="word" and r["label"] in (0,1) and not (r["ambiguous"] or r["in_content_cut"]):
            w = clean(r["text"])
            if w:
                total[w] += 1
                cut[w] += r["label"]
    rates = [dict(word=w, cut=cut[w], total=n, cut_rate=round(cut[w]/n, 8))
             for w,n in total.items() if n>=20]
    csv_out(OUT/"word_cut_rates.csv", sorted(rates, key=lambda r:(-r["cut_rate"],-r["total"],r["word"])))


if __name__ == "__main__":
    prepare()


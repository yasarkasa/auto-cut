#!/usr/bin/env python3
"""Independent scorer for the Cutback-override task (standard library only).

Task (v2): for every candidate unit (a word or an untranscribed voiced region),
predict whether the editor removed it in the final edit (label 1 = cut) or kept
it (label 0). Units inside long content cuts are excluded. The competitor
(Cutback) is scored as an ordinary prediction file (system_id "cutback").

This module never imports pipeline code. It reads two kinds of JSONL files:

candidates.jsonl (one row per candidate, written by the pipeline):
    cand_id, episode, speaker, src_start_s, src_end_s, dur_s,
    label (0/1 or null), ambiguous (bool), in_content_cut (bool), split

predictions JSONL (one row per candidate, system, condition and seed):
    cand_id, system_id, modalities, condition_id, seed, score, threshold, pred

and an episode duration file (JSON: {"episode": seconds}) for the per-10-minute
denominator. The denominator is the raw episode duration, the same for every
system, so systems are compared on identical time.

Metrics (positive class = cut):
    restore  = pred 1, label 0  (editor must put the audio back)
    recut    = pred 0, label 1  (editor must still cut it)
    corrections_per_10min = (restore + recut) * 600 / sum(episode seconds)
Also: accuracy, balanced accuracy, F1 of the positive class (f1_pos; "cut" in task v2)
and of the negative class (f1_revert; "keep" in task v2), ROC AUC from scores.
Column names accept_true/revert_true come from task v1: read them as true positive
and true negative.

Uncertainty: cluster bootstrap over fixed source-time windows (default 180 s per
episode), resampled jointly for all systems so that differences are paired.
Paired decisions: exact two-sided McNemar test.

Usage:
    python3 evaluation/score.py --candidates data/derived/candidates.jsonl \
        --durations configs/episode_durations.json --split test \
        --pred results/predictions/*.jsonl --out results/eval/ \
        --reference cutback --boot 2000 --seed 0
"""
from __future__ import annotations

import argparse
import csv
import glob
import json
import math
import os
import random
import sys
from collections import defaultdict

WINDOW_S_DEFAULT = 180.0


# ---------------------------------------------------------------- loading
def read_jsonl(path):
    rows = []
    with open(path, encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as e:
                raise ValueError(f"{path}:{n}: invalid JSON ({e})") from e
    return rows


def load_candidates(path, split=None):
    """Return {cand_id: row} for scorable candidates of the requested split."""
    out = {}
    for r in read_jsonl(path):
        cid = r["cand_id"]
        if cid in out:
            raise ValueError(f"duplicate cand_id in candidates: {cid}")
        if r.get("ambiguous") or r.get("in_content_cut"):
            continue
        if r.get("label") not in (0, 1):
            continue
        if split is not None and r.get("split") != split:
            continue
        if float(r["src_end_s"]) <= float(r["src_start_s"]):
            raise ValueError(f"empty or inverted interval: {cid}")
        out[cid] = r
    return out


def load_predictions(paths, cands):
    """Return {(system, condition, seed): {cand_id: (pred, score)}} after checks."""
    runs = defaultdict(dict)
    for p in paths:
        for r in read_jsonl(p):
            key = (r["system_id"], r.get("condition_id", "clean"), r.get("seed", 0))
            cid = r["cand_id"]
            if cid not in cands:
                continue  # other split, ambiguous, or excluded
            if cid in runs[key]:
                raise ValueError(f"duplicate prediction {key} {cid}")
            pred = int(r["pred"])
            if pred not in (0, 1):
                raise ValueError(f"pred must be 0/1: {key} {cid}")
            score = r.get("score")
            thr = r.get("threshold")
            if score is not None and thr is not None:
                if (float(score) >= float(thr)) != bool(pred):
                    raise ValueError(f"pred inconsistent with score/threshold: {key} {cid}")
            runs[key][cid] = (pred, None if score is None else float(score))
    for key, d in runs.items():
        missing = set(cands) - set(d)
        if missing:
            raise ValueError(f"{key}: {len(missing)} candidates have no prediction "
                             f"(e.g. {sorted(missing)[:3]})")
    return dict(runs)


def cutback_run(cands):
    """The competitor accepts every candidate it proposed."""
    return {cid: (1, 1.0) for cid in cands}


# ---------------------------------------------------------------- metrics
def confusion(ids, labels, run):
    tp = fp = tn = fn = 0
    for cid in ids:
        y = labels[cid]
        p = run[cid][0]
        if p == 1 and y == 1:
            tp += 1
        elif p == 1 and y == 0:
            fp += 1
        elif p == 0 and y == 0:
            tn += 1
        else:
            fn += 1
    return tp, fp, tn, fn


def auc(ids, labels, run):
    """ROC AUC by rank (ties get average rank). None if undefined."""
    pairs = [(run[c][1], labels[c]) for c in ids if run[c][1] is not None]
    if len(pairs) < len(ids):
        return None
    pos = sum(1 for _, y in pairs if y == 1)
    neg = len(pairs) - pos
    if pos == 0 or neg == 0:
        return None
    pairs.sort(key=lambda t: t[0])
    ranks = [0.0] * len(pairs)
    i = 0
    while i < len(pairs):
        j = i
        while j + 1 < len(pairs) and pairs[j + 1][0] == pairs[i][0]:
            j += 1
        avg = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            ranks[k] = avg
        i = j + 1
    rank_pos = sum(r for r, (_, y) in zip(ranks, pairs) if y == 1)
    return (rank_pos - pos * (pos + 1) / 2.0) / (pos * neg)


def summarize(ids, labels, run, seconds):
    tp, fp, tn, fn = confusion(ids, labels, run)
    n = tp + fp + tn + fn
    tpr = tp / (tp + fn) if tp + fn else float("nan")
    tnr = tn / (tn + fp) if tn + fp else float("nan")
    prec_rev = tn / (tn + fn) if tn + fn else float("nan")
    f1_rev = (2 * prec_rev * tnr / (prec_rev + tnr)
              if tn and not math.isnan(prec_rev) and (prec_rev + tnr) > 0 else 0.0)
    prec_pos = tp / (tp + fp) if tp + fp else float("nan")
    f1_pos = (2 * prec_pos * tpr / (prec_pos + tpr)
              if tp and (prec_pos + tpr) > 0 else 0.0)
    return {
        "n": n, "accept_true": tp, "restore": fp, "revert_true": tn, "recut": fn,
        "f1_pos": f1_pos,
        "accuracy": (tp + tn) / n if n else float("nan"),
        "balanced_accuracy": (tpr + tnr) / 2,
        "f1_revert": f1_rev,
        "auc": auc(ids, labels, run),
        "corrections": fp + fn,
        "seconds": seconds,
        "corrections_per_10min": (fp + fn) * 600.0 / seconds if seconds > 0 else float("nan"),
    }


def mcnemar_exact(ids, labels, run_a, run_b):
    """Two-sided exact McNemar p-value on correctness of paired decisions."""
    b = c = 0
    for cid in ids:
        ca = run_a[cid][0] == labels[cid]
        cb = run_b[cid][0] == labels[cid]
        if ca and not cb:
            b += 1
        elif cb and not ca:
            c += 1
    n = b + c
    if n == 0:
        return b, c, 1.0
    k = min(b, c)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / (2 ** n)
    return b, c, min(1.0, 2 * tail)


# ---------------------------------------------------------------- bootstrap
def windows(cands, durations, window_s):
    """Assign each candidate to a (episode, window index); return windows with seconds."""
    member = defaultdict(list)
    for cid, r in cands.items():
        w = int(float(r["src_start_s"]) // window_s)
        member[(r["episode"], w)].append(cid)
    secs = {}
    for ep, total in durations.items():
        nwin = int(math.ceil(total / window_s))
        for w in range(nwin):
            secs[(ep, w)] = min(window_s, total - w * window_s)
    for key in member:
        if key not in secs:
            raise ValueError(f"candidate window {key} lies beyond episode duration")
    return member, secs


def bootstrap(cands, labels, runs, durations, window_s, B, seed, ref):
    member, secs = windows(cands, durations, window_s)
    keys = sorted(secs)
    rng = random.Random(seed)
    draws = defaultdict(list)
    diffs = defaultdict(list)
    for _ in range(B):
        sample = [keys[rng.randrange(len(keys))] for _ in keys]
        ids = [cid for k in sample for cid in member.get(k, [])]
        sec = sum(secs[k] for k in sample)
        vals = {}
        for name, run in runs.items():
            _, fp, _, fn = confusion(ids, labels, run)
            vals[name] = (fp + fn) * 600.0 / sec
            draws[name].append(vals[name])
        if ref in vals:
            for name in runs:
                diffs[name].append(vals[name] - vals[ref])
    def ci(xs):
        xs = sorted(xs)
        return xs[int(0.025 * (len(xs) - 1))], xs[int(0.975 * (len(xs) - 1))]
    return ({k: ci(v) for k, v in draws.items()},
            {k: ci(v) for k, v in diffs.items()})


# ---------------------------------------------------------------- main
def run_name(key):
    system, cond, seed = key
    return f"{system}|{cond}|seed{seed}"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--candidates", required=True)
    ap.add_argument("--durations", required=True, help="JSON {episode: seconds}")
    ap.add_argument("--split", default=None)
    ap.add_argument("--pred", nargs="*", default=[], help="prediction JSONL files or globs")
    ap.add_argument("--out", required=True)
    ap.add_argument("--reference", default="cutback|clean|seed0")
    ap.add_argument("--window", type=float, default=WINDOW_S_DEFAULT)
    ap.add_argument("--boot", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--implicit-accept-all", action="store_true",
                    help="add a reference run that predicts 1 for every candidate")
    a = ap.parse_args(argv)

    cands = load_candidates(a.candidates, a.split)
    if not cands:
        sys.exit("no scorable candidates for this split")
    with open(a.durations, encoding="utf-8") as f:
        durations = {k: float(v) for k, v in json.load(f).items()}
    eps = {r["episode"] for r in cands.values()}
    missing = eps - set(durations)
    if missing:
        sys.exit(f"durations missing for episodes: {sorted(missing)}")
    durations = {k: v for k, v in durations.items() if k in eps}
    seconds = sum(durations.values())
    labels = {cid: int(r["label"]) for cid, r in cands.items()}
    ids = sorted(cands)

    paths = sorted({p for g in a.pred for p in glob.glob(g)})
    runs = {run_name(k): v for k, v in load_predictions(paths, cands).items()}
    if a.implicit_accept_all:
        runs.setdefault("accept_all|clean|seed0", cutback_run(cands))

    os.makedirs(a.out, exist_ok=True)
    cis, dcis = bootstrap(cands, labels, runs, durations, a.window, a.boot, a.seed, a.reference)

    rows = []
    for name in sorted(runs):
        s = summarize(ids, labels, runs[name], seconds)
        system, cond, seed = name.split("|")
        s.update(system=system, condition=cond, seed=seed[4:])
        s["cpm_ci_low"], s["cpm_ci_high"] = cis[name]
        if a.reference in runs:
            b, c, p = mcnemar_exact(ids, labels, runs[name], runs[a.reference])
            s["mcnemar_b_only_this"], s["mcnemar_c_only_ref"], s["mcnemar_p"] = b, c, p
            s["diff_cpm_ci_low"], s["diff_cpm_ci_high"] = dcis.get(name, (None, None))
        rows.append(s)

    cols = ["system", "condition", "seed", "n", "accept_true", "restore", "revert_true",
            "recut", "accuracy", "balanced_accuracy", "f1_pos", "f1_revert", "auc", "corrections",
            "seconds", "corrections_per_10min", "cpm_ci_low", "cpm_ci_high",
            "diff_cpm_ci_low", "diff_cpm_ci_high", "mcnemar_b_only_this",
            "mcnemar_c_only_ref", "mcnemar_p"]
    out_csv = os.path.join(a.out, f"scores_{a.split or 'all'}.csv")
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow(r)
    meta = {"candidates": a.candidates, "split": a.split, "n_candidates": len(ids),
            "n_accept": sum(labels.values()), "seconds": seconds,
            "episodes": sorted(eps), "window_s": a.window, "boot": a.boot,
            "seed": a.seed, "reference": a.reference, "prediction_files": paths}
    with open(os.path.join(a.out, f"scores_{a.split or 'all'}.meta.json"), "w",
              encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    print(f"wrote {out_csv} ({len(rows)} runs, {len(ids)} candidates)")


if __name__ == "__main__":
    main()

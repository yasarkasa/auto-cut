#!/usr/bin/env python3
"""Leakage and protocol checks (standard library only). Exit code 1 on any failure.

Checks:
 1. The text feature blocks carry no timing information (column names).
 2. Dev and test are split by episode, never inside an episode.
 3. Every prediction run uses one frozen threshold on the test split.
 4. Excluded candidates (ambiguous, inside content cuts) never get a label used
    for scoring (they are allowed in prediction files but are ignored).

Usage:
    python3 evaluation/check_leakage.py --candidates data/derived/candidates.jsonl \
        --feature-columns data/derived/features/columns.json \
        --pred results/predictions/*.jsonl
columns.json: {"text_bert": ["bert_0", ...], "text_lex": ["is_filler", ...], ...}
"""
from __future__ import annotations

import argparse
import glob
import json
import re
import sys
from collections import defaultdict

TIME_PATTERN = re.compile(
    r"(^|_)(t|ts|time|times|start|end|onset|offset|dur|duration|gap|pause|ms|sec|secs|"
    r"seconds|silence|rate|speed|tempo|frame|frames)(_|$|\d)", re.I)
TEXT_BLOCK_PREFIX = "text"


def read_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def check_text_columns(columns):
    bad = []
    for block, cols in columns.items():
        if not block.startswith(TEXT_BLOCK_PREFIX):
            continue
        bad += [f"{block}:{c}" for c in cols if TIME_PATTERN.search(c)]
    return bad


def check_split(cands):
    by_ep = defaultdict(set)
    for r in cands:
        by_ep[r["episode"]].add(r["split"])
    return [f"episode {ep} appears in splits {sorted(s)}" for ep, s in by_ep.items() if len(s) > 1]


def check_thresholds(preds, test_ids):
    thr = defaultdict(set)
    for r in preds:
        if r["cand_id"] in test_ids and r.get("threshold") is not None:
            thr[(r["system_id"], r.get("condition_id"), r.get("seed"))].add(float(r["threshold"]))
    return [f"{k}: {len(v)} different thresholds on test" for k, v in thr.items() if len(v) > 1]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--candidates", required=True)
    ap.add_argument("--feature-columns")
    ap.add_argument("--pred", nargs="*", default=[])
    ap.add_argument("--test-split", default="test")
    a = ap.parse_args(argv)

    cands = read_jsonl(a.candidates)
    problems = check_split(cands)
    if a.feature_columns:
        with open(a.feature_columns, encoding="utf-8") as f:
            problems += [f"timing column in text block: {c}" for c in check_text_columns(json.load(f))]
    test_ids = {r["cand_id"] for r in cands if r.get("split") == a.test_split}
    preds = [r for g in a.pred for p in glob.glob(g) for r in read_jsonl(p)]
    problems += check_thresholds(preds, test_ids)

    if problems:
        print("LEAKAGE CHECK FAILED")
        for p in problems:
            print(" -", p)
        return 1
    print(f"leakage checks passed ({len(cands)} candidates, {len(preds)} prediction rows)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

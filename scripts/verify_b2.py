"""Verify C and B2 files without reading Premiere edits or computing test labels."""
import csv
import json
from collections import Counter
from pathlib import Path

DATA = Path("data/derived")
OUT = Path("results/data")


def main():
    if not __debug__:
        raise RuntimeError("Assertions must be enabled")
    cfg = json.loads(Path("configs/episodes.yaml").read_text())
    files = list((DATA/"asr").glob("*.words.json"))
    word_counts = {}
    for ep, info in cfg.items():
        for speaker, seconds in info["raw_seconds"].items():
            for suffix, model in [("", "large-v3-turbo"), (".plain", "large-v3-turbo"),
                                  (".small", "small")]:
                p = DATA/"asr"/f"{ep}_{speaker}{suffix}.words.json"
                t = json.loads(p.read_text())
                assert t["model"] == model and t["language"] == "tr"
                assert t["duration"] == seconds and t["words"]
                assert all(0 <= w["start"] < w["end"] <= seconds and w["text"].strip()
                           for w in t["words"]), p
                if not suffix:
                    word_counts[ep, speaker] = len(t["words"])
    assert len(files) == 3*len(word_counts)
    metrics = list(csv.DictReader(Path("results/resources.csv").read_text().splitlines()))
    for stage in ["decode", "recut", "fillers", "plain", "small"]:
        measurements = [r for r in metrics if r["stage"] == stage]
        assert len(measurements) == len(word_counts)
        assert {(r["episode"],r["speaker"]) for r in measurements} == set(word_counts)
        for r in measurements:
            assert abs(float(r["rtf"])-float(r["elapsed_s"])/float(r["audio_s"])) < 1e-6
    totals = {}
    for name, stages in {"recut_with_fillers":["recut","fillers"],
                         "plain":["plain"], "small":["small"], "decode":["decode"]}.items():
        elapsed = sum(float(r["elapsed_s"]) for r in metrics if r["stage"] in stages)
        seconds = sum(float(r["audio_s"]) for r in metrics if r["stage"] == stages[0])
        totals[name] = dict(seconds=round(elapsed, 4), rtf=round(elapsed/seconds, 6))
    seen = set()
    counts, words = Counter(), Counter()
    with (DATA/"units.jsonl").open() as f, Path("results/predictions/cutback_clean_0.jsonl").open() as g:
        for r, p in zip(map(json.loads, f), map(json.loads, g), strict=True):
            ep, sp = r["episode"], r["speaker"]
            assert r["cand_id"] == p["cand_id"] and r["cand_id"] not in seen
            seen.add(r["cand_id"])
            assert p["pred"] in (0,1) and p["score"] == p["pred"] and p["threshold"] == 0.5
            assert p["system_id"] == "cutback" and p["condition_id"] == "clean" and p["seed"] == 0
            assert 0 <= r["src_start_s"] < r["src_end_s"] <= cfg[ep]["raw_seconds"][sp]
            assert abs(r["src_end_s"]-r["src_start_s"]-r["dur_s"]) < 1e-8
            if r["kind"] == "word":
                assert r["text"]
                words[ep, sp] += 1
            else:
                assert r["kind"] == "voiced_gap" and not r["text"] and r["dur_s"] >= .15
            if ep == "mecra4":
                assert r["split"] == "test"
                assert all(r[k] is None for k in ("label", "ambiguous", "in_content_cut"))
            else:
                assert r["split"] == "dev"
                assert (r["label"] in (0,1)) + r["ambiguous"] + r["in_content_cut"] == 1
            counts[ep] += 1
    assert words == word_counts
    stats = list(csv.DictReader((OUT/"unit_stats.csv").read_text().splitlines()))
    assert {r["episode"]:int(r["units"]) for r in stats} == counts
    assert all(not v for r in stats if r["episode"]=="mecra4"
               for k,v in r.items() if k not in ("episode","units"))
    report = dict(status="PASS", transcripts=len(files), matched_units_and_predictions=len(seen),
                  test_outcomes="sealed", stages=totals)
    (OUT/"validation_b2.json").write_text(json.dumps(report, indent=2)+"\n")
    print(report)


if __name__ == "__main__":
    main()


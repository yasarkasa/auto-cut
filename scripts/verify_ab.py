"""Independent A/B checks at 1 ms resolution. Run from repository root, with NumPy."""
import csv
import json
from pathlib import Path

import numpy as np

OUT = Path("results/data")
DATA = Path("data/derived")


def mask(rows, key, file, seconds):
    result = np.ones(round(seconds*1000), dtype=bool)
    for r in rows:
        if r["source"] == file and all(r[k] == v for k, v in key.items()):
            a, b = r["src_start_tick"], r["src_end_tick"]
            assert a % 254016000 == b % 254016000 == 0
            result[a//254016000:b//254016000] = False
    assert not result.all()
    return result


def runs(x):
    return np.flatnonzero(np.diff(x, prepend=False, append=False)).reshape(-1, 2)


def hist(lengths):
    return "|".join(map(str, np.histogram(lengths, [0,300,700,1500,3000,10000])[0]))


def check(ep, cfg, stats, rows):
    blind = ep == "mecra4"
    edits = [r for r in map(json.loads, (DATA/"edits"/f"{ep}.jsonl").read_text().splitlines())
             if not blind or r["project"] == cfg["roughcut"]["project"]]
    expected, lengths, added = {}, [], []
    discrepancies = {}
    for role in (["roughcut"] if blind else ["roughcut", "final"]):
        for r in edits:
            if r["source"] not in cfg["sources"].values() or not all(
                    r[k] == v for k, v in cfg[role].items()):
                continue
            diff = round(r["src_end_s"]-r["src_start_s"]-
                         (r["timeline_end_s"]-r["timeline_start_s"]), 6)
            if diff:
                key = f"{role} {r['source']} source_minus_timeline_s={diff}"
                discrepancies[key] = discrepancies.get(key, 0)+1
    for speaker, file in cfg["sources"].items():
        duration = cfg["raw_seconds"][speaker]
        rough = mask(edits, cfg["roughcut"], file, duration)
        if not blind:
            final = mask(edits, cfg["final"], file, duration)
            content = np.zeros_like(final)
            for a, b in runs(final):
                if b-a > 10000:
                    content[a:b] = True
            added.extend(b-a for a, b in runs(final & ~rough) if b-a < 10000)
        for a, b in runs(rough):
            if 150 <= b-a <= 10000:
                lengths.append(b-a)
                outcome = (None, None, None)
                if not blind:
                    ratio = final[a:b].mean()
                    if content[a:b].all():
                        outcome = (None, False, True)
                    elif 0 < ratio < .5:
                        outcome = (None, True, False)
                    else:
                        outcome = (int(ratio >= .5), False, False)
                expected[speaker, a/1000, b/1000] = outcome
    assert len(rows) == len(expected) == int(stats["candidates"])
    assert stats["candidate_hist"] == hist(lengths)
    for r in rows:
        assert r["split"] == cfg["split"]
        assert abs(r["src_end_s"]-r["src_start_s"]-r["dur_s"]) < 1e-9
        assert expected.pop((r["speaker"], r["src_start_s"], r["src_end_s"])) == (
            r["label"], r["ambiguous"], r["in_content_cut"])
    if blind:
        assert stats["status"] == "blind"
        assert all(not stats[k] for k in ("reverted","accepted","ambiguous","in_content_cut",
                                          "accept_rate","added","added_hist"))
    else:
        assert int(stats["added"]) == len(added) and stats["added_hist"] == hist(added)
        for i, name in enumerate(("reverted","accepted")):
            assert int(stats[name]) == sum(r["label"] == i for r in rows)
        for name in ("ambiguous", "in_content_cut"):
            assert int(stats[name]) == sum(r[name] for r in rows)
        n = int(stats["accepted"])
        assert float(stats["accept_rate"]) == round(n/(n+int(stats["reverted"])), 6)
        assert (stats["status"] == "STOP") == (int(stats["reverted"]) < 30)
    return discrepancies


def main():
    if not __debug__:
        raise RuntimeError("Assertions must be enabled")
    config = json.loads(Path("configs/episodes.yaml").read_text())
    durations = json.loads(Path("configs/episode_durations.json").read_text())
    stats = {r["episode"]: r for r in csv.DictReader((OUT/"candidate_stats.csv").read_text().splitlines())}
    checks = list(csv.DictReader((OUT/"final_sequence_check.csv").read_text().splitlines()))
    rows = list(map(json.loads, (DATA/"candidates.jsonl").read_text().splitlines()))
    assert len({r["cand_id"] for r in rows}) == len(rows)
    assert set(config) == set(stats) == {r["episode"] for r in rows} == {r["episode"] for r in checks}
    discrepancies = {}
    for r in checks:
        ep = r["episode"]
        assert durations[ep] == max(config[ep]["raw_seconds"].values())
        assert float(r["rms_corr"]) > .95 and abs(float(r["delta_s"])) < .1
        assert all(r[k] == config[ep]["final"][k] for k in ("project", "sequence"))
        subset = [row for row in rows if row["episode"] == ep]
        discrepancies[ep] = check(ep, config[ep], stats[ep], subset)
    report = dict(episodes=len(config), unique_candidates=len(rows), validation="PASS",
                  test_labels_computed=False, clip_duration_mismatches=discrepancies)
    (OUT/"validation.json").write_text(json.dumps(report, indent=2)+"\n")
    print(report)


if __name__ == "__main__":
    main()


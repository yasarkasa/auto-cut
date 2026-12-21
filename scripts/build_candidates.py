"""Build source-time candidates. Test outcomes are never computed in this stage."""
import csv
import json
import time
from pathlib import Path

TICKS = 254016000000
MINIMUM = TICKS * 15 // 100
LONG = TICKS * 10
DATA = Path("data/derived")
OUT = Path("results/data")


def complement(kept, end):
    """Complement of a union on [0,end), including trimmed heads and tails."""
    cursor = 0
    for a, b in sorted(kept):
        a, b = max(a, 0), min(b, end)
        if b <= a:
            continue
        if a > cursor:
            yield cursor, a
        cursor = max(cursor, b)
    if cursor < end:
        yield cursor, end


def removed(edits, sequence, source, end):
    kept = [(r["src_start_tick"], r["src_end_tick"]) for r in edits
            if r["source"] == source and all(r[k] == v for k, v in sequence.items())]
    if not kept:
        raise ValueError((sequence, source))
    return list(complement(kept, end))


def label(a, b, final):
    if final is None:
        return None, None, None
    overlap = 0
    for x, y in final:
        if x >= b:
            break
        if y <= a:
            continue
        if x <= a and b <= y and y-x > LONG:
            return None, False, True
        overlap += min(y, b)-max(x, a)
    if 2*overlap >= b-a:
        return 1, False, False
    if overlap:
        return None, True, False
    return 0, False, False


def added_lengths(final, rough, end):
    # Connected components of R_fin minus R_cb. Filter length after subtraction.
    for x, y in complement(rough, end):
        for a, b in final:
            if a >= y:
                break
            length = min(b, y)-max(a, x)
            if 0 < length < LONG:
                yield length


def histogram(lengths):
    # Bins [0,.3), [.3,.7), [.7,1.5), [1.5,3), [3,10] seconds.
    bins = [0]*5
    for d in lengths:
        bins[sum(10*d >= t*TICKS for t in (3, 7, 15, 30))] += 1
    return "|".join(map(str, bins))


def build(ep, cfg):
    blind = cfg["split"] == "test"
    if blind != (ep == "mecra4") or cfg["split"] not in ("test", "dev"):
        raise ValueError("Unexpected split")
    if cfg["roughcut"] == cfg["final"]:
        raise ValueError("Identical snapshots")
    with (DATA/"edits"/f"{ep}.jsonl").open(encoding="utf-8") as f:
        edits = [r for r in map(json.loads, f)
                 if not blind or (r["project"], r["uid"]) ==
                 (cfg["roughcut"]["project"], cfg["roughcut"]["uid"])]
    rows, lengths, extra = [], [], []
    for speaker, source in cfg["sources"].items():
        end = round(cfg["raw_seconds"][speaker]*TICKS)
        rough = removed(edits, cfg["roughcut"], source, end)
        final = None
        if not blind:
            final = removed(edits, cfg["final"], source, end)
            extra.extend(added_lengths(final, rough, end))
        for a, b in rough:
            if not MINIMUM <= b-a <= LONG:
                continue
            value, ambiguous, content = label(a, b, final)
            lengths.append(b-a)
            rows.append(dict(cand_id=f"{ep}_{speaker}_{a}_{b}", episode=ep, speaker=speaker,
                             src_start_s=a/TICKS, src_end_s=b/TICKS, dur_s=(b-a)/TICKS,
                             label=value, ambiguous=ambiguous, in_content_cut=content,
                             split=cfg["split"]))
    stats = dict(episode=ep, split=cfg["split"], candidates=len(rows),
                 accepted=None, reverted=None, ambiguous=None, in_content_cut=None,
                 accept_rate=None, candidate_hist=histogram(lengths),
                 added=None, added_hist=None, status="blind")
    if not blind:
        accepted = sum(r["label"] == 1 for r in rows)
        reverted = sum(r["label"] == 0 for r in rows)
        scored = accepted+reverted
        stats.update(accepted=accepted, reverted=reverted,
                     ambiguous=sum(r["ambiguous"] for r in rows),
                     in_content_cut=sum(r["in_content_cut"] for r in rows),
                     accept_rate=round(accepted/scored, 6) if scored else None,
                     added=len(extra), added_hist=histogram(extra),
                     status="STOP" if reverted < 30 else "ok")
    return rows, stats


def write_csv(name, rows):
    with (OUT/name).open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main():
    start = time.perf_counter()
    OUT.mkdir(parents=True, exist_ok=True)
    episodes = json.loads(Path("configs/episodes.yaml").read_text(encoding="utf-8"))
    reports = []
    with (DATA/"candidates.jsonl").open("w", encoding="utf-8") as file:
        for ep, cfg in episodes.items():
            rows, stats = build(ep, cfg)
            for row in rows:
                print(json.dumps(row), file=file)
            reports.append(stats)
    write_csv("candidate_stats.csv", reports)
    write_csv("candidate_runtime.csv", [dict(elapsed_s=round(time.perf_counter()-start, 3))])
    stops = [row["episode"] for row in reports if row["status"] == "STOP"]
    if stops:
        raise SystemExit("STOP: fewer than 30 reversions in " + ", ".join(stops))


if __name__ == "__main__":
    main()


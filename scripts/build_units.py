"""Task B2. Run after Recut and --dolgu. No test outcomes are computed."""
import bisect
import csv
import json
import re
import time
import unicodedata
from collections import Counter
from pathlib import Path

import numpy as np

from build_candidates import DATA, LONG, OUT, TICKS, removed

ASR = DATA/"asr"
PRED = Path("results/predictions/cutback_clean_0.jsonl")
FRAME = TICKS//100  # 10 ms
RATE = 16000


def runs(mask):
    edges = np.flatnonzero(np.diff(mask, prepend=False, append=False))
    return edges.reshape(-1, 2).tolist()


def voiced_gaps(pcm, words):
    """Energy islands outside all words. Never bridge across a transcript token."""
    signal = np.memmap(pcm, dtype="<f4", mode="r")
    width = RATE//100
    frames = signal[:len(signal)//width*width].reshape(-1, width)
    power = np.einsum("ij,ij->i", frames, frames) / width
    db = 10*np.log10(power + 1e-18)
    occupied = np.zeros(len(db), dtype=bool)
    for a, b, _, _ in words:
        occupied[a//FRAME:(b+FRAME-1)//FRAME] = True
    # Recut-style relative threshold plus an absolute floor for gated recordings.
    threshold = max(-60., float(np.median(db[occupied]))-15)
    active = (db > threshold) & ~occupied
    islands = active.copy()
    for i, j in runs(~active):
        if i and j < len(active) and j-i <= 3 and not occupied[i:j].any():
            islands[i:j] = True
    gaps = [(i*FRAME, j*FRAME, "voiced_gap", "") for i, j in runs(islands)
            if j-i >= 15 and active[i:j].sum() >= 15]
    return gaps, threshold


class Cuts:
    """Sorted disjoint source intervals, stored in integer Premiere ticks."""
    def __init__(self, ranges):
        self.ranges = ranges
        self.ends = [b for _, b in ranges]

    def overlap(self, a, b):
        i = bisect.bisect_right(self.ends, a)
        length, content = 0, False
        while i < len(self.ranges):
            x, y = self.ranges[i]
            if x >= b:
                break
            length += min(b, y)-max(a, x)
            if x <= a and b <= y and y-x >= LONG:
                content = True
            i += 1
        return length, content


def outcome(a, b, final):
    if final is None:
        return None, None, None
    length, content = final.overlap(a, b)
    if content:
        return None, False, True
    if 2*length >= b-a:
        return 1, False, False
    if length:
        return None, True, False
    return 0, False, False


def edits_for(ep, cfg):
    blind = ep == "mecra4"
    if cfg["split"] != ("test" if blind else "dev"):
        raise ValueError("Invalid evaluation split")
    rough = cfg["roughcut"]
    if blind and rough["project"] == "main":
        raise ValueError("The main MECRA 4 project contains the final edit")
    with (DATA/"edits"/f"{ep}.jsonl").open() as f:
        if blind:
            # A's JSONL places project first. Do not parse main-project rows.
            prefix = '{"project": ' + json.dumps(rough["project"]) + ','
            return [json.loads(line) for line in f if line.startswith(prefix)]
        return [json.loads(line) for line in f]


def units(ep, cfg, speaker, edits):
    key = f"{ep}_{speaker}"
    source = cfg["sources"][speaker]
    duration = round(cfg["raw_seconds"][speaker]*TICKS)
    transcript = json.loads((ASR/f"{key}.words.json").read_text())
    pcm = ASR/"work"/f"{key}.f32"
    if round(transcript["duration"]*TICKS) != duration or pcm.stat().st_size*TICKS != duration*RATE*4:
        raise ValueError(f"Audio length mismatch: {key}")
    words = [(round(w["start"]*TICKS), round(w["end"]*TICKS), "word", w["text"])
             for w in transcript["words"]]
    if not words or any(not (0 <= a < b <= duration and text.strip()) for a, b, _, text in words):
        raise ValueError(f"Invalid word timings: {key}")
    gaps, threshold = voiced_gaps(pcm, words)
    baseline = Cuts(removed(edits, cfg["roughcut"], source, duration))
    final = None
    if ep != "mecra4":
        final = Cuts(removed(edits, cfg["final"], source, duration))
    rows, predictions = [], []
    prev = 0
    for idx, (a, b, kind, text) in enumerate(sorted(words+gaps)):
        if a < prev:
            raise ValueError((key, "overlapping units", a, prev))
        prev = b
        cand_id = f"{key}_{idx:06d}"
        label, ambiguous, content = outcome(a, b, final)
        rows.append(dict(cand_id=cand_id, episode=ep, speaker=speaker,
                         src_start_s=a/TICKS, src_end_s=b/TICKS, dur_s=(b-a)/TICKS,
                         label=label, ambiguous=ambiguous, in_content_cut=content,
                         split=cfg["split"], kind=kind, text=text))
        # Apply the same majority rule to Cutback. A tie is a cut.
        pred = int(2*baseline.overlap(a, b)[0] >= b-a)
        predictions.append(dict(cand_id=cand_id, system_id="cutback", modalities=["audio"],
                                condition_id="clean", seed=0, score=pred, threshold=0.5, pred=pred))
    return rows, predictions, threshold


def normalized(text):
    text = unicodedata.normalize("NFC", text).replace("İ", "i").replace("I", "ı").lower()
    return re.sub(r"^[^\w]+|[^\w]+$", "", text)


def summary(ep, rows):
    result = dict(episode=ep, units=len(rows))
    if ep == "mecra4":
        if any(r[k] is not None for r in rows for k in ("label","ambiguous","in_content_cut")):
            raise ValueError("Test labels must remain sealed")
        return result
    valid = [r for r in rows if r["label"] is not None]
    result.update(ambiguous=sum(r["ambiguous"] for r in rows),
                  in_content_cut=sum(r["in_content_cut"] for r in rows))
    for kind in ("", "word", "voiced_gap"):
        group = [r for r in valid if not kind or r["kind"] == kind]
        cuts = sum(r["label"] for r in group)
        prefix = kind+"_" if kind else ""
        result[prefix+"scored"] = len(group)
        result[prefix+"cut"] = cuts
        result[prefix+"cut_rate"] = round(cuts/len(group), 6) if group else None
    if len(valid)+result["ambiguous"]+result["in_content_cut"] != len(rows):
        raise ValueError("Label counts do not balance")
    freq = Counter(normalized(r["text"]) for r in valid if r["kind"] == "word" and r["label"])
    freq.pop("", None)
    result["top30_cut_words"] = "|".join(f"{w}:{n}" for w, n in freq.most_common(30))
    return result


def write_csv(name, rows):
    with (OUT/name).open("w", newline="") as f:
        writer = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main():
    start = time.perf_counter()
    episodes = json.loads(Path("configs/episodes.yaml").read_text())
    if set(episodes) != {f"mecra{i}" for i in range(1,5)}:
        raise ValueError("Incomplete configuration")
    OUT.mkdir(exist_ok=True, parents=True)
    PRED.parent.mkdir(exist_ok=True, parents=True)
    output = DATA/"units.jsonl"
    stats, reliability, energy = [], [], []
    with output.with_suffix(".tmp").open("w") as u, PRED.with_suffix(".tmp").open("w") as p:
        for ep, cfg in sorted(episodes.items()):
            edits = edits_for(ep, cfg)
            episode = []
            for speaker in cfg["sources"]:
                rows, preds, level = units(ep, cfg, speaker, edits)
                episode.extend(rows)
                for unit, pred in zip(rows, preds, strict=True):
                    print(json.dumps(unit, ensure_ascii=False), file=u)
                    print(json.dumps(pred), file=p)
                if ep != "mecra4":
                    energy.append(dict(episode=ep, speaker=speaker, threshold_dbfs=round(level, 4)))
            evidence = cfg["roughcut_evidence"]
            reliability.append(dict(episode=ep, **cfg["roughcut"], evidence=evidence,
                                    reliability="named" if evidence == "named_roughcut" else "proxy"))
            stats.append(summary(ep, episode))
    output.with_suffix(".tmp").replace(output)
    PRED.with_suffix(".tmp").replace(PRED)
    write_csv("cutback_evidence.csv", reliability)
    write_csv("energy_thresholds.csv", energy)
    write_csv("units_runtime.csv", [dict(elapsed_s=round(time.perf_counter()-start, 4))])
    write_csv("unit_stats.csv", stats)


if __name__ == "__main__":
    main()


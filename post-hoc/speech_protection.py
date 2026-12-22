#!/usr/bin/env python3
"""Post-hoc: does the editor's audio agree with ours in time, and does protecting speech help?

The main score counts whole units. A unit is a cut when the editor removed at least half
of it, so a cut word can still contain speech that the editor kept. This script compares
the timelines instead, in 10 ms frames, and measures one output rule:
  1. an untranscribed voiced region longer than any in training is never cut;
  2. when at least S of a cut word is quiet, only its quiet parts are cut.
S is chosen on MECRA 1-3 (out-of-fold decisions). The models and thresholds are unchanged.

Needs the private inputs (mono PCM, timelines, five-vote logs) and NumPy.
Run from the repository root: python3 -B post-hoc/speech_protection.py
"""
import collections, csv, importlib.util, json, sys, types
from pathlib import Path
import numpy as np

FRAME, RATE = 100, 16000              # 10 ms frames of 16 kHz audio
LONGEST = 1.04                        # longest voiced region in MECRA 1-3, seconds
PAD, ISLAND, BRIDGE = 3, 5, 3         # frames: margin, shortest kept island, bridged dip
GRID = [0, .2, .3, .4, .5, .6, .7, .8]
DEV, POST = ("mecra1", "mecra2", "mecra3"), ("mecra4", "poser0", "poser2bonus")
WINDOW, REPLICATES, SEED = 180, 2000, 20261222

PKG = next(p for p in ("autocut", "podcast_cut_tr") if Path(p, "render.py").exists())
try:
    import soundfile  # noqa: F401  render.py imports it, plan() does not use it
except ImportError:
    sys.modules["soundfile"] = types.ModuleType("soundfile")
_spec = importlib.util.spec_from_file_location("render", f"{PKG}/render.py")
render = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(render)
PAUSE = json.loads(Path("configs/pause.json").read_text())


def rows(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f]


def runs(mask):
    d = np.diff(np.r_[0, mask.astype(int), 0])
    return list(zip(np.where(d == 1)[0], np.where(d == -1)[0]))


def protect(units, voiced, share):
    """Return units with protected speech marked as kept. Input decisions are not modified."""
    out = []
    for u in units:
        u = dict(u)
        start, end = u["src_start_s"], u["src_end_s"]
        inside = voiced[round(start * FRAME):round(end * FRAME)].copy()
        if u["pred"] and u["kind"] != "word" and end - start > LONGEST:
            u["pred"] = 0
        if not u["pred"] or u["kind"] != "word" or not len(inside) or 1 - inside.mean() < share:
            out.append(u); continue
        for i, j in runs(~inside):
            if i and j < len(inside) and j - i <= BRIDGE: inside[i:j] = True
        islands = []
        for i, j in runs(inside):
            if j - i < ISLAND: continue
            i, j = max(0, i - PAD), min(len(inside), j + PAD)
            if islands and i <= islands[-1][1]: islands[-1][1] = j
            else: islands.append([i, j])
        cursor = start
        for i, j in islands:
            a, b = max(start + i / FRAME, cursor), min(start + j / FRAME, end)
            if a > cursor: out.append(dict(u, src_start_s=cursor, src_end_s=a))
            out.append(dict(u, pred=0, src_start_s=a, src_end_s=b)); cursor = b
        if cursor < end - 1e-9: out.append(dict(u, src_start_s=cursor))
    return out


def kept_frames(units, n):
    units = [dict(dict(text="", score=0, votes=0), **u) for u in units]
    mask = np.zeros(n, bool)
    for a, b in render.plan(units, dict(rate=RATE, frames=n * RATE // FRAME), PAUSE)[1]:
        mask[round(a * FRAME / RATE):round(b * FRAME / RATE)] = True
    return mask


def voiced_frames(units, pcm):
    """The unit builder's own rule: 15 dB below the median word frame, floor -60 dBFS."""
    signal = np.memmap(pcm, "<f4", "r"); width = RATE // FRAME
    frames = signal[:len(signal) // width * width].reshape(-1, width)
    db = 10 * np.log10(np.einsum("ij,ij->i", frames, frames) / width + 1e-18)
    words = np.zeros(len(db), bool)
    for u in units:
        if u["kind"] == "word": words[int(u["src_start_s"] * FRAME):int(np.ceil(u["src_end_s"] * FRAME))] = True
    return db > max(-60., float(np.median(db[words])) - 15)


def recordings():
    config = json.loads(Path("configs/episodes.yaml").read_text())

    def clips(ep, source=None):
        return [r for r in rows(f"data/derived/edits/{ep}.jsonl") if (source is None or r["source"] == source)
                and all(r[k] == v for k, v in config[ep]["final"].items())]
    votes = collections.Counter()
    for seed in range(5):
        for r in rows(f"results/v1/predictions/early_clean_{seed}.jsonl"): votes[r["cand_id"]] += r["pred"]
    dev = rows("data/public/units_dev.jsonl")
    found = []
    for ep in DEV:
        for speaker, source in config[ep]["sources"].items():
            units = [dict(u, pred=int(votes[u["cand_id"]] >= 3)) for u in dev if (u["episode"], u["speaker"]) == (ep, speaker)]
            found.append((ep, units, f"data/derived/asr/work/{ep}_{speaker}.f32", clips(ep, source)))
    for ep in POST:
        folder = f"results/deploy/private/{ep}"
        labels, made = rows(f"data/public/units_{ep}.jsonl"), rows(f"{folder}/decisions.jsonl")
        assert all(l["cand_id"].endswith(d["cand_id"]) for l, d in zip(labels, made, strict=True))
        units = [dict(l, pred=d["pred"]) for l, d in zip(labels, made)]
        found.append((ep, units, f"{folder}/mono.f32", clips(ep) if ep == "mecra4" else rows(f"{folder}_clips.jsonl")))
    for ep, units, pcm, timeline in found:
        voiced = voiced_frames(units, pcm); editor = np.zeros(len(voiced), bool)
        for c in timeline:
            a = c["src_start_s"]; b = min(c["src_end_s"], a + c["timeline_end_s"] - c["timeline_start_s"])
            editor[round(a * FRAME):round(b * FRAME)] = True
        scored = np.ones(len(voiced), bool)               # content cuts of 10 s or longer are out of scope
        for a, b in runs(~editor):
            if b - a >= 10 * FRAME: scored[a:b] = False
        yield ep, units, voiced, editor, scored


def windows(units, voiced, editor, scored, share):
    ours = kept_frames(units if share is None else protect(units, voiced, share), len(voiced))
    parts = np.array([scored, voiced & scored & editor & ~ours, voiced & scored & ~editor & ours, ours & scored, editor & scored])
    w = WINDOW * FRAME
    wrong = 0
    for u in units:
        if u["label"] is None or u["ambiguous"] or u["in_content_cut"]: continue
        i = round(u["src_start_s"] * FRAME); j = max(i + 1, round(u["src_end_s"] * FRAME))
        wrong += int((~ours[i:j]).mean() >= .5) != u["label"]
    return np.array([parts[:, i:i + w].sum(1) for i in range(0, len(voiced), w)]) / FRAME, wrong * 600 / (len(voiced) / FRAME)


def summary(w):
    t = w.sum(0); f = 600 / t[0]
    return dict(wrongly_removed_s=t[1] * f, wrongly_kept_s=t[2] * f, speech_error_s=(t[1] + t[2]) * f, output_vs_editor=t[3] / t[4])


def main():
    data = list(recordings()); out = []

    def add(scope, rule, share, w, unit_cpm="", base=None):
        row = dict(scope=scope, rule=rule, quiet_share="" if share is None else share, **{k: round(float(v), 3) for k, v in summary(w).items()},
                   unit_corrections_per_10min=round(unit_cpm, 2) if unit_cpm != "" else "")
        rng = np.random.default_rng(SEED)
        for k in ("wrongly_removed_s", "wrongly_kept_s", "speech_error_s"):
            row[f"change_{k}"] = row[f"low_{k}"] = row[f"high_{k}"] = ""
        if base is not None:
            draws = [rng.integers(0, len(w), len(w)) for _ in range(REPLICATES)]
            for k in ("wrongly_removed_s", "wrongly_kept_s", "speech_error_s"):
                d = [summary(w[i])[k] - summary(base[i])[k] for i in draws]
                row[f"change_{k}"] = round(float(summary(w)[k] - summary(base)[k]), 3)
                row[f"low_{k}"], row[f"high_{k}"] = (round(float(x), 3) for x in np.percentile(d, [2.5, 97.5]))
        out.append(row); return row
    dev = [r for r in data if r[0] in DEV]
    grid = {s: [(ep, windows(u, v, e, k, s)[0]) for ep, u, v, e, k in dev] for s in [None] + GRID}
    pool = lambda s, skip=None: np.concatenate([w for ep, w in grid[s] if ep != skip])
    err = lambda s, skip=None: summary(pool(s, skip))["speech_error_s"]
    for s in [None] + GRID: add("dev mecra1-3", "current" if s is None else "protected", s, pool(s))
    for ep in DEV:
        s = min(GRID, key=lambda x: err(x, ep))
        held = lambda x: np.concatenate([w for e, w in grid[x] if e == ep])
        add(f"dev held out {ep}", "current", None, held(None)); add(f"dev held out {ep}", "protected", s, held(s))
    share = min(GRID, key=err)
    for ep, *rest in data:
        if ep in DEV: continue
        a, ca = windows(*rest, None); b, cb = windows(*rest, share)
        add(f"post-hoc {ep}", "current", None, a, ca); add(f"post-hoc {ep}", "protected", share, b, cb, a)
    path = Path("post-hoc/results/speech_protection.csv")
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, out[0]); w.writeheader(); w.writerows(out)
    print(path.read_text())


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Draw the report's figures from saved results. Needs matplotlib and NumPy.

Run from the repository root: python3 -B docs/report/make_figures.py [out_dir]
Inputs are public files only: score tables, unit tables, cut logs and examples/.
"""
import csv, json, sys, wave
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import FancyBboxPatch

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "docs/report/figures")
INK, SOFT, GRID, BLUE, ORANGE, GREY = "#1b1f27", "#5b6472", "#dfe3ea", "#2a62c9", "#d1571b", "#8d97a8"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "svg.fonttype": "path", "svg.hashsalt": "autocut",
                     "axes.edgecolor": GRID, "axes.labelcolor": SOFT, "xtick.color": SOFT, "ytick.color": INK,
                     "axes.spines.top": False, "axes.spines.right": False, "text.color": INK})


def rows(path):
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def save(fig, name):
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / f"{name}.svg", bbox_inches="tight", pad_inches=0.04, metadata={"Date": None})
    fig.savefig(OUT / f"{name}.png", bbox_inches="tight", pad_inches=0.04, dpi=130, metadata={"Software": None})
    plt.close(fig)


def architecture():
    fig, ax = plt.subplots(figsize=(7.4, 3.2)); ax.set_xlim(-.5, 100.5); ax.set_ylim(-.5, 46); ax.axis("off")

    def box(x, y, w, h, title, text, kind="fixed"):
        face, edge, ink = {"fixed": ("white", INK, INK), "frozen": ("#eef2f9", BLUE, INK), "learned": (ORANGE, ORANGE, "white")}[kind]
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=1.2", fc=face, ec=edge, lw=1.1,
                                    ls="--" if kind == "frozen" else "-"))
        n = text.count("\n") + 1; mid = y + h / 2
        ax.text(x + w / 2, mid + 1.45 * n, title, ha="center", va="center", fontsize=7.8, weight="bold", color=ink)
        ax.text(x + w / 2, mid - 1.7, text, ha="center", va="center", fontsize=6.6, color=ink, linespacing=1.35)

    def arrow(x0, y0, x1, y1):
        ax.annotate("", (x1, y1), (x0, y0), arrowprops=dict(arrowstyle="-|>", color=SOFT, lw=1.1, shrinkA=0, shrinkB=0))
    box(0, 16, 11, 10, "Input", "one mixed WAV".replace(" WAV", "\nWAV"))
    box(16, 31, 29, 11, "XLS-R 300M, layer 12", "mean over unit ± 0.5 s\nPCA 128", "frozen")
    box(16, 18, 29, 9, "Prosody", "duration, RMS, f0, pauses (10)")
    box(16, 1.5, 29, 12, "Recut Türkçe (Whisper)", "words + untranscribed\nvoiced regions = units", "frozen")
    box(50, 10.5, 22, 11, "Turkish BERT", "mean over ± 10 words\nPCA 128", "frozen")
    box(50, 0, 22, 8, "Lexical flags", "filler, repeat, … (4)")
    box(77, 19, 23, 14, "Early fusion", "concatenate → logistic\nregression, 5 seeds,\nmajority vote", "learned")
    box(77, 0, 23, 14, "Output", "speech protection →\npause rule → 10 ms\ncrossfades → edited.wav")
    for a in [(11, 23, 16, 35), (11, 21, 16, 22), (11, 19, 16, 9), (45, 9, 50, 14.5), (45, 5.5, 50, 4), (45, 36.5, 77, 30),
              (45, 23.5, 77, 26.5), (72, 17, 77, 23), (72, 5, 77, 20), (88.5, 19, 88.5, 14)]:
        arrow(*a)
    ax.text(50, 42.5, "Dashed blue: frozen encoder.  Orange: learned.", fontsize=6.8, color=SOFT)
    ax.text(50, 39.3, "The PCA projections are also fitted on training episodes.", fontsize=6.8, color=SOFT)
    save(fig, "fig1_architecture")


def heldout():
    score = {r["system"]: r for r in rows("post-hoc/results/test.csv") if r["split"] == "all" and r["condition"] == "clean"}
    dur = next(r for r in rows("post-hoc/results/duration_baseline.csv") if r["scope"] == "test mecra4" and r["system"] == "duration")
    data = [("Early fusion (main system)", score["early"]), ("Audio only", score["audio"]),
            ("Fusion without BERT", score["early_no_bert"]), ("Late fusion", score["late"]),
            ("Fusion without XLS-R", score["early_no_ssl"]), ("Duration ≥ 0.79 s (post-hoc)", dur),
            ("Text only", score["text"]), ("Keep everything", score["rule_dur"]), ("Filler rule", score["rule_filler"])]
    fig, ax = plt.subplots(figsize=(7.2, 3.1))
    for i, (_, r) in enumerate(data):
        v, lo, hi = (float(r[k]) for k in ("cpm", "low", "high")); c = ORANGE if i == 0 else BLUE
        ax.plot([lo, hi], [i, i], color=c, lw=2, solid_capstyle="round", alpha=.55); ax.plot(v, i, "o", color=c, ms=7)
        ax.text(hi + 4, i, f"{v:.1f}", va="center", fontsize=8.5, weight="bold" if i == 0 else "normal")
    ax.set_yticks(range(len(data)), [n for n, _ in data]); ax.invert_yaxis(); ax.set_xlim(0, 285)
    ax.set_xlabel("Corrections per 10 minutes (lower is better), with 95% CI"); ax.grid(axis="x", color=GRID, lw=.7)
    ax.set_axisbelow(True); ax.tick_params(length=0); ax.spines["left"].set_visible(False)
    save(fig, "fig2_heldout")


def behaviour():
    eb = [r for r in rows("evaluation/results/test/error_breakdown.csv") if r["group"] == "duration"]
    bins = ["<0.2s", "0.2-0.5s", "0.5-1s", ">=1s"]; names = ["< 0.2 s", "0.2–0.5 s", "0.5–1 s", "≥ 1 s"]
    get = lambda s, b: 100 * float(next(r for r in eb if r["system"] == s and r["value"] == b)["recall"])
    fig, (a, b) = plt.subplots(1, 2, figsize=(7.4, 2.7), gridspec_kw=dict(wspace=.62))
    x = np.arange(4)
    for k, (s, n, c) in enumerate((("early", "Early fusion", ORANGE), ("audio", "Audio only", BLUE))):
        v = [get(s, q) for q in bins]; a.bar(x + (k - .5) * .38, v, .35, color=c, label=n)
        for xi, vi in zip(x, v): a.text(xi + (k - .5) * .38, vi + 2, f"{vi:.0f}", ha="center", fontsize=7.5)
    a.set_xticks(x, names, fontsize=7.5); a.set_ylim(0, 112); a.set_yticks([0, 50, 100]); a.set_ylabel("Editor's cuts found (%)")
    a.legend(frameon=False, fontsize=7.5, loc="upper left", borderpad=0); a.set_title("(a) By unit duration", fontsize=9, loc="left", weight="bold")
    a.grid(axis="y", color=GRID, lw=.7); a.set_axisbelow(True); a.tick_params(length=0)
    cond = {r["condition"]: r for r in rows("post-hoc/results/conditions.csv") if r["split"] == "all" and r["system"] == "early"}
    order = [("clean", "Clean"), ("text_small_asr", "Whisper small"), ("text_shuffled", "Text shuffled"),
             ("text_plain_whisper", "Plain Whisper"), ("text_missing", "Text missing"), ("audio_noise_10db", "10 dB noise")]
    for i, (key, _) in enumerate(order):
        r = cond[key]; v, lo, hi = (float(r[k]) for k in ("cpm", "low", "high")); c = ORANGE
        b.plot([lo, hi], [i, i], color=c, lw=2, alpha=.55, solid_capstyle="round"); b.plot(v, i, "o", color=c, ms=6)
        b.text(hi + 5, i, f"{v:.1f}", va="center", fontsize=8)
    b.set_yticks(range(len(order)), [n for _, n in order]); b.invert_yaxis(); b.set_xlim(0, 215); b.grid(axis="x", color=GRID, lw=.7)
    b.set_axisbelow(True); b.tick_params(length=0); b.spines["left"].set_visible(False)
    b.set_xlabel("Corrections per 10 minutes, 95% CI"); b.set_title("(b) Early fusion with degraded input", fontsize=9, loc="left", weight="bold")
    save(fig, "fig3_behaviour")


def example():
    start, end = 4736.0, 4796.0
    with wave.open("examples/tipik_ham.wav") as w:
        assert w.getsampwidth() == 3 and w.getnchannels() == 1
        q = np.frombuffer(w.readframes(w.getnframes()), np.uint8).reshape(-1, 3).astype(np.int32); rate = w.getframerate()
    s = ((q[:, 0] << 8 | q[:, 1] << 16 | q[:, 2] << 24) >> 8) / 8388608
    n = 900; hop = len(s) // n; peak = np.abs(s[:n * hop]).reshape(n, hop).max(1); t = (np.arange(n) + .5) * hop / rate
    log = Path("results/deploy/mecra4/kesimler.csv"); tool = {"model": [], "pause": []}
    for r in rows(log):
        a, b = float(r["start_s"]) - start, float(r["end_s"]) - start
        if b > 0 and a < end - start: tool["pause" if r["reason"] == "pause" else "model"].append((max(a, 0), min(b, 60) - max(a, 0)))
    editor, content = [], []
    for line in open("data/public/units_mecra4.jsonl", encoding="utf-8"):
        u = json.loads(line)
        if (u["label"] == 1 or u["in_content_cut"]) and u["src_end_s"] > start and u["src_start_s"] < end:
            a, b = max(u["src_start_s"] - start, 0), min(u["src_end_s"] - start, 60)
            (content if u["in_content_cut"] else editor).append((a, b - a))
    fig, (a, b) = plt.subplots(2, 1, figsize=(7.4, 2.3), sharex=True, gridspec_kw=dict(height_ratios=[1.5, 1.2], hspace=.08))
    a.fill_between(t, -peak, peak, color=GREY, lw=0); a.axis("off"); a.set_ylim(-.45, .45)
    b.broken_barh(tool["model"], (2.1, .7), color=ORANGE); b.broken_barh(tool["pause"], (1.1, .7), color="#eaa37c"); b.broken_barh(editor, (.1, .7), color=BLUE)
    b.broken_barh(content, (.1, .7), color="#a9c0ea")
    b.set_yticks([2.45, 1.45, .45], ["Tool: model cuts", "Tool: pause rule", "Editor: units cut"]); b.set_ylim(0, 3); b.set_xlim(0, 60)
    b.set_xlabel("Seconds in the public excerpt (MECRA 4, 78:56–79:56)"); b.tick_params(length=0); b.spines["left"].set_visible(False)
    b.grid(axis="x", color=GRID, lw=.7); b.set_axisbelow(True)
    save(fig, "fig4_example")


if __name__ == "__main__":
    architecture(); heldout(); behaviour(); example()
    print("figures written to", OUT)

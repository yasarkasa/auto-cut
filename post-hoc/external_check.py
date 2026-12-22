#!/usr/bin/env python3
"""Run the editor on independent, openly licensed Turkish recordings.

There are no editor labels for these shows, so nothing here measures accuracy.
The script reports what is cut, and whether the kept words survive the edit.
Excerpt rule, fixed before any run: 10 minutes starting at one third of the file.

Run from the repository root:
  .venv/bin/python -B post-hoc/external_check.py ../auto-cut-external/run --no-protect
  .venv/bin/python -B post-hoc/external_check.py ../auto-cut-external/run-protected
The first command matches external_summary.csv, the second external_summary_protected.csv.
"""
import csv, hashlib, importlib, json, re, subprocess, sys, unicodedata, urllib.request
from pathlib import Path

ROOT = Path.cwd()
sys.path.insert(0, str(ROOT))
PKG = "autocut" if (ROOT / "autocut").is_dir() else "podcast_cut_tr"
SECONDS = 600
IA = "https://archive.org/download/"
SHOWS = {
    "gerisi_hikaye_4": ("GerisiHikayeBolum4/Gerisi%20Hikaye%20Bolum%204.mp3", "555971b3469bef1f5aed688f4594bdae75384d56", "CC0 1.0"),
    "gozlem_odasi": ("gozlem_odasi_tasarimci_201607/gozlem_odasi_11.11.2015.mp3", "740c7773e0a38f0fe20e216b2358c1559d3f20a5", "CC0 1.0"),
    "tuhaf_gecmis": ("tgp-s02e05/tg5.mp3", "2154a02c066b206a001c138a546f652c0d66bb65", "CC BY 4.0"),
    "musterek_yerimiz_38": ("MusterekYerimiz-38/kad%C4%B1n%20koop.mp3", "08211e24ca369acf8697f4b5f57ee12021d85497", "CC BY 4.0"),
    "bahane_akbay": ("BahaneBagerAkbayZeynepOzkazanc03012014/Bahane_BagerAkbay%26ZeynepOzkazanc_03-01-2014.ogg", "f725a8f3139488a8c07b0d754bb4a9fd6999fd6e", "CC BY-SA 3.0"),
}
SOUND = re.compile(r"^(e+|ı+|a+|ee+m*|ı+m+|h?m+|e+h|ı+h)$")
SOFT = set("şey yani işte hani aslında falan böyle".split())


def norm(text):
    text = unicodedata.normalize("NFC", text).replace("I", "ı").replace("İ", "i").lower()
    return "".join(c for c in text if c.isalnum())


def fetch(name, folder):
    path, sha1, _ = SHOWS[name]
    src = folder / ("source" + Path(path).suffix)
    if not src.exists() or hashlib.sha1(src.read_bytes()).hexdigest() != sha1:
        with urllib.request.urlopen(urllib.request.Request(IA + path, headers={"User-Agent": "Mozilla/5.0"}), timeout=120) as r:
            src.write_bytes(r.read())
    if hashlib.sha1(src.read_bytes()).hexdigest() != sha1:
        raise SystemExit(f"checksum mismatch: {name}")
    wav = folder / "excerpt.wav"
    if not wav.exists():
        import soundfile as sf
        with sf.SoundFile(src) as f:
            start = len(f) // 3
            f.seek(start)
            sf.write(wav, f.read(SECONDS * f.samplerate, dtype="float32", always_2d=True), f.samplerate, subtype="PCM_24")
        (folder / "excerpt.json").write_text(json.dumps(dict(start_s=start / sf.info(src).samplerate, seconds=SECONDS)))
    return wav


def align(ref, hyp):
    """Per-reference-word survival from a Levenshtein alignment, plus insertions."""
    import numpy as np
    n, m = len(ref), len(hyp)
    d = np.zeros((n + 1, m + 1), np.int32); d[:, 0] = np.arange(n + 1); d[0] = np.arange(m + 1)
    ids = {w: i for i, w in enumerate(set(ref) | set(hyp))}
    h = np.array([ids[w] for w in hyp], np.int32); steps = np.arange(m + 1)
    for i in range(1, n + 1):
        row = np.empty(m + 1, np.int32); row[0] = i
        row[1:] = np.minimum(d[i - 1, 1:] + 1, d[i - 1, :-1] + (h != ids[ref[i - 1]]))
        d[i] = np.minimum.accumulate(row - steps) + steps
    ok = [False] * n; i, j, ins = n, m, 0
    while i or j:
        if i and j and d[i, j] == d[i - 1, j - 1] + (ref[i - 1] != hyp[j - 1]):
            ok[i - 1] = ref[i - 1] == hyp[j - 1]; i -= 1; j -= 1
        elif i and d[i, j] == d[i - 1, j] + 1: i -= 1
        else: ins += 1; j -= 1
    return ok, ins


def kind(units, i):
    u = units[i]
    if u["kind"] != "word": return "voiced_region"
    w = norm(u["text"])
    if SOUND.match(w): return "filler_sound"
    if any(v["kind"] == "word" and norm(v["text"]) == w for v in units[max(0, i - 2):i] + units[i + 1:i + 3]): return "repeat"
    return "filler_word" if w in SOFT else "other_word"


def main(out, protect):
    app = importlib.import_module(PKG + ".__main__"); asr = importlib.import_module(PKG + ".recut")
    render = importlib.import_module(PKG + ".render"); pause = json.loads((ROOT / "configs/pause.json").read_text())
    table, types = [], []
    for name in SHOWS:
        folder = out / name; folder.mkdir(parents=True, exist_ok=True)
        wav = fetch(name, folder); done = folder / "summary.json"; audit = folder / "audit"
        if not done.exists(): done.write_text(json.dumps(app.edit(wav, folder / "edit", audit, speech_protection=protect), default=str))
        run = json.loads(done.read_text())
        units = [json.loads(s) for s in (audit / "decisions.jsonl").read_text().splitlines()]
        info = run["source"]; edited = next(p for n in ("edited.wav", "kurgu.wav") if (p := folder / "edit" / n).exists())
        control = folder / "control.wav"                       # the same words, pauses shortened, no model cuts
        if not control.exists(): render.render(wav, control, render.plan([dict(u, pred=0) for u in units], info, pause)[1], info["rate"])
        scores = {}
        for tag, audio, kept in (("edited", edited, [i for i, u in enumerate(units) if u["kind"] == "word" and not u["pred"]]),
                                 ("control", control, [i for i, u in enumerate(units) if u["kind"] == "word"])):
            asr.recut(audio, folder / ("asr_" + tag))
            heard = [w for x in json.loads((folder / ("asr_" + tag) / "words.json").read_text())["words"] for w in [norm(x["text"])] if w]
            kept = [i for i in kept if norm(units[i]["text"])]
            ok, ins = align([norm(units[i]["text"]) for i in kept], heard); scores[tag] = dict(zip(kept, ok)), ins
        near = [i for i in scores["edited"][0] if any(units[j]["pred"] for j in (i - 1, i + 1) if 0 <= j < len(units))]
        pct = lambda s, ix: round(100 * sum(not s[i] for i in ix) / len(ix), 2) if ix else None
        far = [i for i in scores["edited"][0] if i not in set(near)]
        cut = [i for i, u in enumerate(units) if u["pred"]]
        table.append(dict(show=name, licence=SHOWS[name][2], raw_s=round(info["seconds"], 2), output_s=round(run["output_seconds"], 2),
            ratio=round(run["output_seconds"] / info["seconds"], 4), contrast_db=round(run["noise_contrast_db"][0], 2), warning=bool(run["warning"]),
            units=len(units), words=sum(u["kind"] == "word" for u in units), model_cuts=len(cut), cut_pct=round(100 * len(cut) / len(units), 2),
            cuts_per_10min=round(len(cut) * 600 / info["seconds"], 1), pause_cuts=run["pause_cuts"], rtf=round(run["rtf"], 4),
            lost_near_cut_pct=pct(scores["edited"][0], near), control_same_words_pct=pct(scores["control"][0], near), near_n=len(near),
            lost_far_pct=pct(scores["edited"][0], far), control_far_pct=pct(scores["control"][0], far), far_n=len(far)))
        for k in ("filler_sound", "filler_word", "repeat", "voiced_region", "other_word"):
            for lo, hi in ((0, .2), (.2, .5), (.5, 1), (1, 1e9)):
                ix = [i for i, u in enumerate(units) if lo <= u["dur_s"] < hi and kind(units, i) == k]
                types.append(dict(show=name, kind=k, dur_from_s=lo, dur_to_s=hi if hi < 1e8 else "", units=len(ix), cut=sum(units[i]["pred"] for i in ix)))
        print(json.dumps(table[-1], ensure_ascii=False), flush=True)
        for path, data in ((out / "external_summary.csv", table), (out / "external_types.csv", types)):
            with path.open("w", newline="") as f:
                w = csv.DictWriter(f, data[0]); w.writeheader(); w.writerows(data)


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve(), "--no-protect" not in sys.argv[2:])

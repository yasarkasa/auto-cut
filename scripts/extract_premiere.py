"""Extract Premiere audio edits and compare candidate sequences with released WAVs.

Run from repository root with Python 3.12+ and NumPy. Only data/raw copies are read.
Each project copy has its own sequence namespace. Config is JSON (valid YAML 1.2).
"""
import csv
import gzip
import json
import time
import unicodedata
import wave
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np

TICKS = 254016000000
RATE = 16000
FPS = 50  # non-overlapping 20 ms envelope windows
RAW = Path("data/raw")
EDITS = Path("data/derived/edits")
OUT = Path("results/data")
CONFIG = Path("configs")
# Baselines are chosen from project history, independently of labels and acceptance rates.
# No snapshot can establish whether manual work had already begun.
SOURCES = {
    "mecra1": ("Resident Evil", "20261018-205756-431", "first_edited_timestamp_proxy"),
    "mecra2": ("Digger", "Sequence 01 - RoughCut", "named_roughcut"),
    "mecra3": ("Primetime", "Semih", "earliest_autosave_proxy"),
    "mecra4": ("You Can See Everything", "Eren - RoughCut", "earliest_autosave_proxy"),
}


def nfc(s):
    return unicodedata.normalize("NFC", s)


def extract(path):
    with gzip.open(path, "rb") as stream:
        root = ET.parse(stream).getroot()
    objects = {x.get("ObjectID") or x.get("ObjectUID"): x for x in root}

    def resolve(ref):
        return objects[ref.get("ObjectRef") or ref.get("ObjectURef")]

    def row(ref, track):
        item = resolve(ref).find("ClipTrackItem")
        sub = resolve(item.find("SubClip"))
        clip = resolve(sub.find("Clip")).find("Clip")
        source = resolve(clip.find("Source"))
        media = resolve(source.find("MediaSource/Media"))
        file = nfc(Path(media.findtext("FilePath") or media.findtext("RelativePath")
                        or media.findtext("Title")).name)
        start = int(item.findtext("TrackItem/Start", "0"))
        end = int(item.findtext("TrackItem/End"))
        a = int(clip.findtext("InPoint", "0"))
        b = int(clip.findtext("OutPoint", str(a + end - start)))
        if end <= start or b <= a:
            raise ValueError((path, file, start, end, a, b))
        return dict(track=track, source=file, src_start_tick=a, src_end_tick=b,
                    src_start_s=a/TICKS, src_end_s=b/TICKS,
                    timeline_start_s=start/TICKS, timeline_end_s=end/TICKS)

    for seq in root.findall("Sequence"):
        rows = []
        tracks = []
        for ref in seq.findall("TrackGroups/TrackGroup/Second"):
            group = resolve(ref)
            if group.tag != "AudioTrackGroup":
                continue
            for link in group.findall("TrackGroup/Tracks/Track"):
                track = resolve(link).find("ClipTrack")
                if track.findtext("Track/IsMuted") == "true":
                    raise ValueError(f"Muted track in {path}")
                number = int(link.get("Index")) + 1
                refs = track.findall("ClipItems/TrackItems/TrackItem")
                tracks.append(len(refs))
                rows.extend(row(i, number) for i in refs)
        yield dict(sequence=seq.findtext("Name"), uid=seq.get("ObjectUID"),
                   track_counts=tracks), rows


def read_audio(path):
    """Downmix stereo PCM and decimate 48 -> 16 kHz with a centered windowed sinc."""
    f = np.sinc(np.arange(-30, 31)/3) * np.hamming(61)
    kernel = (f / f.sum()).astype(np.float32)
    with wave.open(str(path)) as w:
        width = w.getsampwidth()
        if (w.getframerate(), w.getnchannels()) != (48000, 2) or width not in (2, 3):
            raise ValueError(path)
        total = w.getnframes()
        mono = np.empty((total + 2)//3, np.float32)
        chunk = 48000 * 30
        for first in range(0, total, chunk):
            lo = max(0, first-30)
            hi = min(total, first+chunk)
            w.setpos(lo)
            data = w.readframes(hi-lo+30)
            if width == 2:
                x = np.frombuffer(data, "<i2").astype(np.float32)
            else:
                p = np.frombuffer(data, np.uint8).reshape(-1, 3).astype(np.int32)
                x = ((p[:, 2] << 24 >> 8) + (p[:, 1] << 8) + p[:, 0]).astype(np.float32)
            x = (x[::2] + x[1::2]) / float(1 << (8*width))
            mono[first//3:(hi+2)//3] = np.convolve(x, kernel, "same")[first-lo:hi-lo:3]
    return mono, total/48000


def envelope(rows, audio, duration):
    # Keep timeline gaps and music-only tails. Use actual timeline length at 1x
    # from InPoint for playback, retaining original XML OutPoint for source labels.
    mix = np.zeros(round(duration*RATE), np.float32)
    for r in rows:
        if r["source"] not in audio:
            continue
        src = audio[r["source"]]
        a = round(r["src_start_s"]*RATE)
        i = round(r["timeline_start_s"]*RATE)
        j = round(r["timeline_end_s"]*RATE)
        n = min(j-i, len(src)-a, r["src_end_tick"]*RATE//TICKS-a)
        if min(i, a, n) < 0:
            raise ValueError(r)
        mix[i:i+n] += src[a:a+n]
    return rms(mix)


def rms(x):
    size = RATE//FPS
    frames = x[:len(x)//size*size].reshape(-1, size)
    return np.sqrt(np.einsum("ij,ij->i", frames, frames)/size).astype(float)


def align(x, y):
    """Pearson on overlapping RMS windows. Positive lag means release starts later."""
    limit = min(60*FPS, min(len(x), len(y))//5)
    lag = np.arange(-limit, limit+1)
    i = np.maximum(0, -lag)
    j = np.maximum(0, lag)
    n = np.minimum(len(x)-i, len(y)-j)
    length = 1 << (len(x)+len(y)-1).bit_length()
    xy = np.fft.irfft(np.fft.rfft(y, length)*np.fft.rfft(x, length).conj(), length)[lag]

    def sums(v, start):
        cs = np.r_[0., v.cumsum()]
        return cs[start+n]-cs[start]

    sx, sy = sums(x, i), sums(y, j)
    den = np.sqrt((sums(x*x, i)-sx*sx/n)*(sums(y*y, j)-sy*sy/n))
    corrs = (xy-sx*sy/n)/den
    k = np.nanargmax(corrs)
    # A single global match can hide an edit in the middle. Check local agreement too.
    parts = []
    for t in range(0, n[k], FPS*60):
        m = min(FPS*60, n[k]-t)
        if m >= FPS*10:
            parts.append(np.corrcoef(x[i[k]+t:i[k]+t+m], y[j[k]+t:j[k]+t+m])[0, 1])
    return dict(lag_s=float(lag[k]/FPS), rms_corr=round(float(corrs[k]), 6),
                median_window_corr=round(float(np.nanmedian(parts)), 6),
                overlap_s=float(n[k]/FPS))


def write_csv(name, rows):
    with (OUT/name).open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def only(paths):
    [path] = paths
    return path


def process(ep, folder, rough, evidence, audit):
    base = RAW/folder
    main = only(base.glob("*.prproj"))
    backups = sorted((base/"autosaves").glob(main.stem+"--*.prproj"))
    rough_project = backups[0] if evidence == "earliest_autosave_proxy" else main
    files = list(base.glob("*.wav"))
    speakers = {who: only(p for p in files if p.name.startswith(who))
                for who in ("Eren", "Semih")}
    release = only(p for p in files if p not in speakers.values())
    audio, lengths = {}, {}
    for who, path in speakers.items():
        audio[nfc(path.name)], lengths[who] = read_audio(path)
    signal, published = read_audio(release)
    ref = rms(signal)
    del signal
    candidates, cache = [], {}
    baseline = None
    with (EDITS/f"{ep}.jsonl").open("w", encoding="utf-8") as out:
        for project in [main, *backups]:
            version = "main" if project == main else project.stem[-19:]
            for meta, rows in extract(project):
                name = meta["sequence"]
                key = dict(project=version, sequence=name, uid=meta["uid"])
                clips = [r for r in rows if r["source"] in audio]
                duration = max((r["timeline_end_s"] for r in rows), default=0)
                record = dict(episode=ep, **key, track_counts="|".join(map(str, meta["track_counts"])),
                              timeline_s=round(duration, 6), delta_s=round(duration-published, 6),
                              lag_s=None, rms_corr=None, median_window_corr=None, overlap_s=None)
                audit.append(record)
                if project == main or (project == rough_project and name == rough):
                    for row in rows:
                        print(json.dumps({**key, **row}, ensure_ascii=False), file=out)
                if not clips:
                    continue
                if {r["source"] for r in clips} != set(audio):
                    raise ValueError((ep, key, "missing speaker"))
                signature = (duration, tuple((r["source"], r["src_start_tick"], r["src_end_tick"],
                                               r["timeline_start_s"], r["timeline_end_s"]) for r in clips))
                if signature not in cache:
                    cache[signature] = align(envelope(rows, audio, duration), ref)
                record.update(cache[signature])
                candidates.append(record)
                if project == rough_project and name == rough:
                    baseline = key
    if baseline is None:
        raise ValueError((ep, "missing rough cut"))
    # Full-length candidates only. Break ties by duration, then prefer current project.
    close = [r for r in candidates if abs(r["delta_s"]) <= 0.01*published]
    best = max(close, key=lambda r: (r["rms_corr"], -abs(r["delta_s"]), r["project"]=="main"))
    final = {k: best[k] for k in baseline}
    if final == baseline:
        raise ValueError("No independent baseline")
    if final["project"] != "main":
        project = only(p for p in backups if p.stem.endswith(final["project"]))
        with (EDITS/f"{ep}.jsonl").open("a", encoding="utf-8") as out:
            for meta, rows in extract(project):
                if meta["uid"] == final["uid"]:
                    for row in rows:
                        print(json.dumps({**final, **row}, ensure_ascii=False), file=out)
    config = dict(folder=folder, split="test" if ep=="mecra4" else "dev",
                  sources={k: nfc(p.name) for k, p in speakers.items()}, raw_seconds=lengths,
                  published=nfc(release.name), roughcut=baseline, roughcut_evidence=evidence,
                  final=final)
    check = dict(episode=ep, sequence=best["sequence"], project=best["project"],
                 timeline_s=best["timeline_s"], published_s=published, delta_s=best["delta_s"],
                 lag_s=best["lag_s"], rms_corr=best["rms_corr"],
                 median_window_corr=best["median_window_corr"])
    return config, check


def main():
    started = time.perf_counter()
    for d in (CONFIG, EDITS, OUT):
        d.mkdir(parents=True, exist_ok=True)
    episodes, audit, checks = {}, [], []
    for ep, spec in SOURCES.items():
        episodes[ep], row = process(ep, *spec, audit)
        checks.append(row)
        print(row, flush=True)
    # Two parallel recordings share one denominator. Use the longest raw microphone.
    durations = {ep: max(cfg["raw_seconds"].values()) for ep, cfg in episodes.items()}
    for path, obj in [("episodes.yaml", episodes), ("episode_durations.json", durations)]:
        (CONFIG/path).write_text(json.dumps(obj, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    write_csv("sequence_audit.csv", audit)
    write_csv("final_sequence_check.csv", checks)
    write_csv("extract_runtime.csv", [dict(elapsed_s=round(time.perf_counter()-started, 3))])


if __name__ == "__main__":
    main()


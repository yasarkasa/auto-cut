"""Local CLI and web application for one mix or synchronous microphones."""
import argparse
import importlib.metadata
import json
import platform
import resource
import tempfile
import time
from pathlib import Path

from . import __version__, protect
from .analysis import DENSITY, prepare, extract, vote
from .infer import frozen
from .inputs import as_wav
from .models import MODELS, one_edit, resolve
from .multitrack import validate, mix, consensus
from .noise import warning
from .recut import ROOT, save, sha
from .render import plan, render, cuts_csv
from .telemetry import enrich


def edit(source, out, audit=None, **options):
    sources = [source] if isinstance(source, (str, Path)) else source
    with as_wav([Path(p).resolve(strict=True) for p in sources]) as wavs:
        info = validate(wavs)
        with one_edit():
            return edit_wavs(wavs, info, out, audit, **options)


def edit_wavs(sources, info, out, audit=None, *, density="normal", asr_model=None, stems=False,
              speech_protection=True, trim_ends=False, progress=lambda stage, i, n: None):
    started = time.perf_counter()
    n = len(sources)
    if density not in DENSITY:
        raise ValueError("Invalid cut density.")
    spec = frozen()
    settings = ROOT/"configs/pause.json"
    pause = json.loads(settings.read_text())
    threshold = json.loads((ROOT/"configs/noise.json").read_text())["threshold_db"]
    out = Path(out).resolve()
    out.mkdir(exist_ok=True, parents=True)
    files = ["edited.wav", "cuts.csv", "run.json"]
    if stems and n > 1:
        files.extend(f"edited_{i}.wav" for i in range(1, n+1))
    for name in files:
        dest = out/name
        if dest.exists() and any(dest.samefile(p) for p in sources):
            raise ValueError("An output file cannot overwrite an input recording.")

    with tempfile.TemporaryDirectory(dir=out) as temp:
        tmp = Path(temp)
        work = Path(audit).resolve() if audit else tmp
        work.mkdir(exist_ok=True, parents=True)
        dirs = [work/f"track_{i+1}" if n > 1 else work for i in range(n)]
        reports, tracks = [], []
        for i, path in enumerate(sources):
            progress("asr", i+1, n)
            reports.append(prepare(path, dirs[i], asr_model))
        contrasts = [r["contrast_db"] for r in reports]
        notice = next((w for d in contrasts if (w := warning(d, threshold))), None)
        if notice:
            print(notice, flush=True)
        progress("features", 1, n)
        if any(r["words"] for r in reports):
            resolve("bert")
            resolve("xlsr")
        for i, folder in enumerate(dirs):
            progress("features", i+1, n)
            tracks.append(extract(folder, reports[i]))
        for i, data in enumerate(tracks):
            progress("decision", i+1, n)
            vote(dirs[i], reports[i], data, spec, density, audit)
        progress("merge", 1, 1)
        records = []
        for i, r in enumerate(reports):
            records.extend(dict(s, track=i+1) for s in r["records"])

        def measure(stage, t):
            records.append(dict(stage=stage, elapsed_s=time.perf_counter()-t,
                                peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss))

        t = time.perf_counter()
        protected_tracks, protected_seconds = [], []
        for data, folder in zip(tracks, dirs, strict=True):
            protected, seconds = protect.apply(data, folder) if speech_protection else (data, 0.)
            protected_tracks.append(protected)
            protected_seconds.append(seconds)
        combined = protected_tracks[0] if n == 1 else consensus(protected_tracks, dirs, info)
        edits, kept = plan(combined, info, pause, trim_ends)
        measure("pause", t)
        t = time.perf_counter()
        raw = sources[0]
        if n > 1:
            raw = tmp/"mix.wav"
            mix(sources, raw, info)
        timeline, frames = render(raw, tmp/files[0], kept, info["rate"])
        if n > 1 and stems:
            for path, name in zip(sources, files[3:], strict=True):
                padded = tmp/"padded.wav"
                mix([path], padded, info)
                _, length = render(padded, tmp/name, kept, info["rate"])
                if length != frames:
                    raise ValueError("Edited track durations do not match.")
        cuts_csv(tmp/files[1], edits)
        if audit:
            save(work/"timeline.json", timeline)
        measure("render", t)
        duration = info["seconds"]
        for r in records:
            r["rtf"] = r["elapsed_s"]/duration
        elapsed = time.perf_counter()-started
        wall = elapsed + sum(s["elapsed_s"] for r in reports if r["cached"]
                             for s in r["records"] if s["stage"] in ("decode", "recut"))
        versions = {name: importlib.metadata.version(name) for name in
                    ("numpy", "torch", "transformers", "librosa", "scikit-learn", "soundfile", "soxr")}
        versions.update(python=platform.python_version(), system=platform.platform(),
                        autocut=__version__, recut="Recut Türkçe / large-v3-turbo",
                        frozen=spec["version"], revisions={k: m["revision"] for k,m in MODELS.items()})
        details = [dict(name=p.name, source=r["source"], asr=r["key"], contrast_db=d,
                        units=len(u), cuts=sum(x["pred"] for x in u))
                   for p,r,d,u in zip(sources, reports, contrasts, tracks, strict=True)]
        summary = dict(input=sources[0].name if n == 1 else [p.name for p in sources],
            source=reports[0]["source"] if n == 1 else info, versions=versions, tracks=details,
            asr=reports[0]["key"] if n == 1 else [r["key"] for r in reports],
            model="early", seeds=spec["seeds"], thresholds=spec["models"]["early"]["threshold"],
            density=density, minimum_votes=DENSITY[density], warning=notice,
            noise_threshold_db=threshold, noise_contrast_db=contrasts,
            speech_protection=protect.receipt(speech_protection, protected_seconds),
            trim_ends=trim_ends,
            decision=f">={DENSITY[density]} votes using per-seed thresholds",
            score="mean seed probability", frozen_sha256=sha(ROOT/"configs/frozen.json"),
            pause_sha256=sha(settings), pause_target_s=pause["target_s"],
            pause_upper_s=pause["upper_s"], crossfade_ms=10, units=sum(map(len,tracks)),
            early_cuts=sum(e["reason"].startswith("early_") for e in edits),
            pause_cuts=sum(not e["reason"].startswith("early_") for e in edits),
            output_seconds=frames/info["rate"], output_frames=frames, output_channels=1,
            elapsed_s=wall, invocation_s=elapsed, asr_precomputed=any(r["cached"] for r in reports),
            rtf=wall/duration, peak_rss_bytes=max(r["peak_rss_bytes"] for r in records),
            memory_scope="largest per-process RSS, not summed across concurrent workers",
            stages=records, files=files)
        save(tmp/files[2], enrich(work, summary))
        for name in files:
            (tmp/name).replace(out/name)
        print(out/files[0], summary["output_seconds"], "s", flush=True)
        return summary


def main():
    parser = argparse.ArgumentParser(prog="python -m autocut", description="Auto-Cut")
    sub = parser.add_subparsers(dest="command", required=True)
    cmd = sub.add_parser("edit", help="Edit one recording or synchronized microphone recordings.")
    cmd.add_argument("source", type=Path, nargs="+")
    cmd.add_argument("--out", required=True, type=Path)
    cmd.add_argument("--audit", type=Path, help="Directory for private audit files and transcripts.")
    cmd.add_argument("--density", choices=DENSITY, default="normal", help="Cut density (default: normal).")
    cmd.add_argument("--stems", action="store_true", help="Save a separate edited WAV for each microphone.")
    cmd.add_argument("--no-protect", action="store_true", help="Disable post-hoc speech protection.")
    cmd.add_argument("--trim-ends", action="store_true", help="Shorten silence at the start and end.")
    app = sub.add_parser("app", help="Open the local editor in your browser.")
    for p in (cmd, app):
        p.add_argument("--asr-model", type=Path, help="Optional directory for the pinned MLX model.")
    args = parser.parse_args()
    if args.command == "app":
        from .web import serve
        serve(edit, args.asr_model)
        return
    try:
        edit(args.source, args.out, args.audit, density=args.density,
             asr_model=args.asr_model, stems=args.stems, speech_protection=not args.no_protect,
             trim_ends=args.trim_ends)
    except (ValueError, OSError, RuntimeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()

"""Conservative common edit timeline for synchronous microphone recordings."""
from contextlib import ExitStack
import json
import numpy as np
import soundfile as sf


def validate(sources):
    if not sources:
        raise ValueError("Select at least one WAV file.")
    tracks = []
    for path in sources:
        try:
            info = sf.info(path)
        except sf.LibsndfileError as exc:
            raise ValueError("Could not read the audio file. Select a valid WAV file.") from exc
        if not info.frames or info.format not in ("WAV", "WAVEX", "RF64"):
            raise ValueError("Empty or invalid WAV file.")
        tracks.append(info)
    if len({t.samplerate for t in tracks}) != 1:
        raise ValueError("All microphone recordings must have the same sample rate.")
    rate = tracks[0].samplerate
    total = max(t.frames for t in tracks)
    if total - min(t.frames for t in tracks) > rate * .5:
        raise ValueError("Recording lengths must differ by no more than 0.5 seconds.")
    return dict(rate=rate, frames=total, seconds=total/rate, channels=1)


def mix(paths, dest, info):
    """Equal gains with zero fill for shorter tails, without loading full WAVs."""
    rate, total = info["rate"], info["frames"]
    with ExitStack() as stack:
        files = [stack.enter_context(sf.SoundFile(p)) for p in paths]
        fmt = "RF64" if total*4+1024 >= 2**32 else "WAV"
        with sf.SoundFile(dest, "w", samplerate=rate, channels=1, subtype="FLOAT", format=fmt) as out:
            for start in range(0, total, rate*10):
                audio = np.zeros(min(rate*10, total-start), np.float32)
                for mic in files:
                    chunk = mic.read(len(audio), always_2d=True, dtype="float32").mean(axis=1)
                    audio[:len(chunk)] += chunk / len(files)
                out.write(audio)


def active_outside_units(work, data):
    """Protect even brief energy above the voiced-gap floor outside ASR units."""
    signal = np.memmap(work/"mono.f32", dtype="<f4", mode="r")
    level = json.loads((work/"energy.json").read_text())["threshold"]
    frames = signal[:len(signal)//160*160].reshape(-1, 160)
    active = np.einsum("ij,ij->i", frames, frames)/160 > 10**((level if level is not None else -60)/10)
    for u in data:
        active[int(np.floor(u["src_start_s"]*100)):int(np.ceil(u["src_end_s"]*100))] = False
    for a, b in np.flatnonzero(np.diff(active, prepend=False, append=False)).reshape(-1, 2):
        yield dict(src_start_s=a/100, src_end_s=b/100, pred=0, kind="active")


def consensus(tracks, workdirs, info):
    """Sweep endpoints. A single keep vetoes any number of simultaneous cuts."""
    rate = info["rate"]
    events = []
    for i, (track, folder) in enumerate(zip(tracks, workdirs, strict=True), 1):
        for unit in [*track, *active_outside_units(folder, track)]:
            a, b = (round(unit[k]*rate) for k in ("src_start_s", "src_end_s"))
            if b <= a:
                continue
            events.extend([(a, 1, i, unit), (b, 0, i, unit)])
    active = {}
    result = []
    prev = 0
    for pos, starts, mic, unit in sorted(events, key=lambda e: e[:3]):
        if active and pos > prev:
            cut = all(u["pred"] for u in active.values())
            if cut:
                # Log the least strongly supported contributor to this common interval.
                channel, source = min(active.items(), key=lambda v: (v[1]["votes"], v[1]["score"]))
                record = dict(source, cand_id=f"{channel}_{source['cand_id']}")
            else:
                record = dict(pred=0)
            if result and result[-1]["src_end_s"] == prev/rate and result[-1].get("cand_id") == record.get("cand_id"):
                result[-1]["src_end_s"] = pos/rate
            else:
                result.append(dict(record, src_start_s=prev/rate, src_end_s=pos/rate))
        if starts:
            active[mic] = unit
        else:
            active.pop(mic)
        prev = pos
    return result

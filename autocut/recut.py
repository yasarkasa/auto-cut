"""Recut Türkçe adapter using the current Python environment, without name hints."""
import json
import os
import resource
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import soundfile as sf
import soxr

from . import control
from .models import NUMBA, ROOT, resolve, sha

MOTOR = Path(__file__).with_name("asr") / "transkript.py"
# Earlier adapters with the same transcription pipeline: before the rename, and report v1.0.
PRIOR_ADAPTERS = ("b4290b85229b5b9886654ee402e108307b34f230cccddf41a1b17663757f4284",
                  "7e32181316e3722e9c531b8a912b4296c5be64e280aff8bfa937f80010c07a05")

def save(path,obj):
    tmp=path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False)+"\n")
    tmp.replace(path)

def decode(source,pcm):
    with sf.SoundFile(source) as audio, pcm.open("wb") as stream:
        if not audio.frames or audio.format not in ("WAV","WAVEX","RF64"):
            raise ValueError("Empty or invalid WAV file.")
        sr=audio.samplerate
        filt=soxr.ResampleStream(sr,16000,1,dtype="float32",quality="HQ") if sr!=16000 else None
        for block in audio.blocks(blocksize=sr*20,dtype="float32",always_2d=True):
            mono=block.mean(1)
            if not np.isfinite(mono).all():raise ValueError("Invalid audio sample.")
            if filt:mono=filt.resample_chunk(mono,last=audio.tell()==audio.frames)
            mono.tofile(stream)
        return dict(rate=sr,channels=audio.channels,frames=audio.frames,seconds=audio.frames/sr,subtype=audio.subtype)

def call(cmd,work,stage,env=None,silent_ok=False):
    control.check()
    log=work/(stage+".log")
    start=time.perf_counter()
    print(stage,flush=True)
    with log.open("w") as f:
        with subprocess.Popen(["/usr/bin/time","-l",*cmd],cwd=work,env=env,stdout=f,stderr=f,stdin=subprocess.PIPE) as p:
            code=control.wait(p)
    control.check()
    logtext=log.read_text()
    silent=bool(silent_ok and code==3 and "konusma_yok" in logtext)
    if code and not silent:raise RuntimeError(stage+"\n"+logtext[-3500:])
    rss=next(int(s.split()[0]) for s in logtext.splitlines() if "maximum resident set size" in s)
    return dict(stage=stage,elapsed_s=time.perf_counter()-start,peak_rss_bytes=rss),silent

def recut(source, work, model=None):
    work.mkdir(exist_ok=True, parents=True)
    pcm = work / "mono.f32"
    transcript = work / "words.json"
    meta = work / "asr.json"
    started = time.perf_counter()
    model = resolve("asr", model)
    key = dict(source_sha256=sha(source), motor_sha256=sha(MOTOR),
               adapter_sha256=sha(Path(__file__)), model_sha256=sha(model / "config.json"),
               worker_sha256=sha(MOTOR.with_name("__main__.py")),
               dependencies_sha256=sha(ROOT / "requirements-asr.txt"))
    if meta.exists():
        prior = json.loads(meta.read_text())
        accepted = [key, *(dict(key, adapter_sha256=old) for old in PRIOR_ADAPTERS)]
        if (prior["key"] not in accepted or sha(transcript) != prior["transcript_sha256"]
                or sha(pcm) != prior["pcm_sha256"]):
            raise ValueError("The cached transcript does not match the input.")
        return prior
    info = decode(source, pcm)
    records = [dict(stage="decode", elapsed_s=time.perf_counter()-started,
                    peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)]
    env = dict(os.environ, HF_HUB_OFFLINE="1", HF_HOME=str(work/"hf"), PYTHONPATH=str(ROOT),
               NUMBA_CACHE_DIR=str(NUMBA), TOKENIZERS_PARALLELISM="false")
    first = work / "first.json"
    # Never reuse a partial run with a missing or unverified receipt.
    first.unlink(missing_ok=True)
    command = [sys.executable, "-B", "-m", "autocut.asr", pcm, model,
               work/"base.json", first, transcript]
    row, silent = call(command, work, "recut", env, True)
    records.append(row)
    if silent:
        save(transcript, dict(words=[], duration=info["seconds"]))
    data = json.loads(transcript.read_text())
    if abs(data["duration"] - info["seconds"]) > .001:
        raise ValueError("The transcript duration does not match the recording.")
    report = dict(key=key, source=info, records=records, words=len(data["words"]),
                  transcript_sha256=sha(transcript), pcm_sha256=sha(pcm))
    save(meta, report)
    print("words", report["words"], flush=True)
    return report

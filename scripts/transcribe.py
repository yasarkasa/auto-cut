"""Local, resumable MECRA ASR. Run with Python 3.12+ and NumPy from repo root."""
import argparse
import csv
import json
import os
import platform
import subprocess
import time
from pathlib import Path

from extract_premiere import read_audio

ENGINE = Path.home() / "Documents/ChatGPT/Sinema Kariyeri/Recut Türkçe/Kaynak"
PYTHON = ENGINE/"build/python/bin/python3.12"
MOTOR = ENGINE/"motor/transkript.py"
TURBO = Path.home()/"Library/Application Support/Recut Türkçe/Model/whisper-large-v3-turbo"
SMALL = Path("data/raw/models/whisper-small").resolve()
ASR = Path("data/derived/asr").resolve()
WORK = ASR/"work"
REPORT = Path("results/resources.csv")
EPISODES = json.loads(Path("configs/episodes.yaml").read_text())
ENV = dict(os.environ, HF_HUB_OFFLINE="1", HF_HOME=str(WORK/"hf"), TOKENIZERS_PARALLELISM="false")


def hints(ep, cfg):
    library = (ENGINE/"Kutuphane/Liste.txt").read_text().split("# MECRA\n", 1)[1]
    names = [x.strip() for x in library.splitlines() if x.strip() and not x.startswith("#")]
    path = WORK/f"{ep}.names.json"
    path.write_text(json.dumps(dict(bolum=["MECRA", *cfg["sources"], cfg["folder"]],
                                    kutuphane=names), ensure_ascii=False))
    return path


def run(stage, key, duration, dest, action):
    receipt = WORK/f"{key}.{stage}.metrics.json"
    if receipt.exists() and dest.exists():
        return
    print("start", stage, key, flush=True)
    start = time.monotonic()
    rss = 0
    if callable(action):
        action()
    else:
        # Keep the pipe open until exit. Recut's parent watchdog stops on stdin EOF.
        with (WORK/f"{key}.{stage}.log").open("w") as log:
            with subprocess.Popen(["/usr/bin/time", "-l", str(PYTHON), "-I", "-B", *action],
                                  stdin=subprocess.PIPE, stdout=log, stderr=log, env=ENV,
                                  cwd=WORK) as process:
                code = process.wait()
            if code:
                raise RuntimeError((key, stage, code, log.name))
        for line in Path(log.name).read_text().splitlines():
            if "maximum resident set size" in line:
                rss = int(line.split()[0])
    elapsed = time.monotonic()-start
    if dest.suffix == ".json":
        output = json.loads(dest.read_text())
        if not output["words"] or abs(output["duration"]-duration) > 0.001:
            raise ValueError(dest)
    elif dest.stat().st_size != round(duration*16000)*4:
        raise ValueError(dest)
    ep, speaker = key.split("_")
    row = dict(stage=stage, episode=ep, speaker=speaker, audio_s=duration,
               elapsed_s=round(elapsed, 4), rtf=round(elapsed/duration, 7),
               peak_rss_bytes=rss or None, machine=platform.machine(), os=platform.system())
    receipt.write_text(json.dumps(row))
    print(row, flush=True)
    rows = [json.loads(p.read_text()) for p in sorted(WORK.glob("*.metrics.json"))]
    tmp = REPORT.with_suffix(".tmp")
    with tmp.open("w", newline="") as f:
        writer = csv.DictWriter(f, list(row), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    tmp.replace(REPORT)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("stages", nargs="+", choices=["recut", "plain", "small"])
    stages = parser.parse_args().stages
    WORK.mkdir(parents=True, exist_ok=True)
    REPORT.parent.mkdir(exist_ok=True)
    for stage in stages:
        for ep, cfg in EPISODES.items():
            names = hints(ep, cfg)
            for who, file in cfg["sources"].items():
                key = f"{ep}_{who}"
                raw = Path("data/raw")/cfg["folder"]/file
                pcm = WORK/f"{key}.f32"
                seconds = cfg["raw_seconds"][who]
                run("decode", key, seconds, pcm, lambda: read_audio(raw)[0].tofile(pcm))
                if stage == "recut":
                    dest = WORK/f"{key}.base.json"
                    run(stage, key, seconds, dest, [MOTOR, pcm, TURBO, dest,
                        WORK/f"{key}.first.json", names, "--sessizligi-at"])
                else:
                    dest = ASR/f"{key}.{stage}.words.json"
                    model = TURBO if stage == "plain" else SMALL
                    if not (model/"config.json").exists():
                        raise FileNotFoundError(model)
                    run(stage, key, seconds, dest, [Path("scripts/whisper_direct.py").resolve(),
                                                    pcm, model, dest])
            if stage == "recut":
                for who in cfg["sources"]:
                    key = f"{ep}_{who}"
                    other = [WORK/f"{ep}_{s}.base.json" for s in cfg["sources"] if s != who]
                    dest = ASR/f"{key}.words.json"
                    run("fillers", key, cfg["raw_seconds"][who], dest, [MOTOR, "--dolgu",
                        WORK/f"{key}.f32", WORK/f"{key}.base.json", dest, *other])


if __name__ == "__main__":
    main()


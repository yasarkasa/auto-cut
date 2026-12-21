"""Unprompted MLX Whisper. No Recut VAD, corrections, second pass or filler detection."""
import json
import sys
from pathlib import Path

import mlx.core as mx
import mlx_whisper
import numpy as np


def main(pcm, model, dest):
    audio = np.memmap(pcm, dtype="<f4", mode="r")
    hz = 16000
    size = 300 * hz  # bound spectrogram memory, no audio skipped or duplicated
    words = []
    mx.random.seed(0)
    for offset in range(0, len(audio), size):
        chunk = audio[offset:offset+size]
        result = mlx_whisper.transcribe(
            np.asarray(chunk), path_or_hf_repo=str(model), word_timestamps=True,
            language="tr", verbose=None, condition_on_previous_text=False,
            temperature=(0.0, 0.2, 0.4))
        for seg in result["segments"]:
            for w in seg.get("words", []):
                text = w["word"].strip()
                start = max(0, round(float(w["start"])*hz))
                end = min(len(chunk), round(float(w["end"])*hz))
                if text and start < end:
                    words.append(dict(text=text, start=(offset+start)/hz, end=(offset+end)/hz))
        mx.clear_cache()
        print(f"{offset+len(chunk)}/{len(audio)}", flush=True)
    out = dict(engine="mlx_whisper", model=model.name.removeprefix("whisper-"),
               language="tr", duration=len(audio)/hz, words=words)
    tmp = dest.with_suffix(".tmp")
    tmp.write_text(json.dumps(out, ensure_ascii=False))
    tmp.replace(dest)


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))


"""Make the public degraded-input example: the raw excerpt plus white noise at 10 dB SNR.

The seed is fixed, so everyone gets the same file. Standard library only.
Run from the repository root: python3 -B examples/add_noise.py reproduction/noisy.wav
"""
import hashlib, math, random, sys, wave
from pathlib import Path

SNR_DB = 10
SEED = 0
PEAK = 2**23 - 1


def main(out):
    with wave.open("examples/tipik_ham.wav") as src:
        assert (src.getnchannels(), src.getsampwidth()) == (1, 3), "expected 24-bit mono"
        params, raw = src.getparams(), src.readframes(src.getnframes())
    x = [int.from_bytes(raw[i:i + 3], "little", signed=True) for i in range(0, len(raw), 3)]
    # The noise level is relative to the mean power of the whole excerpt.
    sigma = math.sqrt(sum(v * v for v in x) / len(x) / 10 ** (SNR_DB / 10))
    rng = random.Random(SEED)
    data = bytearray()
    for v in x:
        y = max(-PEAK - 1, min(PEAK, round(v + rng.gauss(0, sigma))))
        data += y.to_bytes(3, "little", signed=True)
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out), "wb") as dest:
        dest.setparams(params)
        dest.writeframes(bytes(data))
    print(out, "sha256", hashlib.sha256(out.read_bytes()).hexdigest())


if __name__ == "__main__":
    main(sys.argv[1])

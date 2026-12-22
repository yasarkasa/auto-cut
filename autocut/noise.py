"""Local dynamic range as a speech/noise proxy, independent of transcripts."""
import numpy as np
import soundfile as sf

WARNING = "This recording looks noisy. Fewer cuts may be made."


def contrasts(wave, rate=16000):
    """One-second blocks, 20 ms frame powers. Omit digital silence."""
    width = max(1, round(rate/50))
    n = len(wave) // width
    if not n:
        return np.empty(0)
    frames = wave[:width*n].reshape(n, width)
    power = np.einsum("ij,ij->i", frames, frames, dtype=np.float64) / width
    if n < 50:
        power = power[None, :]
    else:
        power = power[:n//50*50].reshape(-1, 50)
    power.sort(axis=1)
    k = max(1, power.shape[1]//10)
    speech = power[:, -k:].mean(axis=1)
    quiet = power[:, :k].mean(axis=1)
    use = speech > 1e-10
    return 10*np.log10((speech[use]+1e-12)/(quiet[use]+1e-12))


def estimate(signal):
    values = contrasts(signal)
    return float(np.median(values)) if len(values) else None


def estimate_input(path):
    # Resampling to the ASR band would discard high-frequency input noise.
    values = []
    with sf.SoundFile(path) as audio:
        size = max(1, round(audio.samplerate/50))*50*30
        for block in audio.blocks(blocksize=size, dtype="float32", always_2d=True):
            values.extend(contrasts(block.mean(axis=1), audio.samplerate))
    return float(np.median(values)) if values else None


def warning(db, threshold):
    return WARNING if db is not None and db < threshold else None

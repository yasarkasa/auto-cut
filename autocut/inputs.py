"""Convert compressed recordings to WAV with the macOS audio tools."""
from contextlib import contextmanager
from pathlib import Path
import subprocess
import tempfile

FORMATS = ("wav", "m4a", "mp3", "aac", "mp4", "aif", "aiff", "caf", "flac")


@contextmanager
def as_wav(sources):
    with tempfile.TemporaryDirectory(prefix="autocut-input-") as folder:
        yield [path if path.suffix.lower() == ".wav" else convert(path, Path(folder)/str(i))
               for i, path in enumerate(sources)]


def convert(path, folder):
    folder.mkdir()
    dest = folder/(path.name+".wav")
    # RF64 has no 4 GB limit.
    done = subprocess.run(["/usr/bin/afconvert", "-f", "RF64", "-d", "LEI24", str(path), str(dest)],
                          capture_output=True, text=True)
    if done.returncode:
        print(done.stderr, flush=True)
        raise ValueError(f"Could not read {path.name}. Use a WAV, M4A, MP3, AIFF, CAF or FLAC recording.")
    return dest

"""Fetch only known public weights. User inputs never enter a request."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
from contextlib import contextmanager
from filelock import FileLock, Timeout

from . import control

ROOT = Path(__file__).resolve().parents[1]
# The Mac app keeps its data outside the signed bundle.
DATA = os.environ.get("AUTOCUT_DATA")
CACHE = Path(DATA) / "models" if DATA else ROOT / "data/raw/models"
NUMBA = Path(DATA) / "numba" if DATA else Path(sys.prefix) / "numba"
MODELS = json.loads((ROOT / "configs/product_models.json").read_text())


class DownloadError(RuntimeError):
    """The message is written for the user."""


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def valid(path, spec):
    return (path.is_file() and path.stat().st_size == spec["bytes"]
            and sha(path) == spec["sha256"])


def download(folder, model, name, spec):
    # Keep unfinished downloads across restarts, but never load partial weights.
    import requests
    dest = folder / name
    part = folder / (name + ".part")
    url = f"https://huggingface.co/{model['repo']}/resolve/{model['revision']}/{name}"
    size = part.stat().st_size if part.exists() else 0
    if size >= spec["bytes"]:
        size = 0
    if shutil.disk_usage(folder).free < spec["bytes"] - size + 500_000_000:
        raise DownloadError(f"Not enough disk space for the models. Free at least {(spec['bytes'] - size) / 1e9 + .5:.1f} GB and try again.")
    headers = {"Accept-Encoding": "identity"}
    if size:
        headers["Range"] = f"bytes={size}-"
    print(f"Downloading model: {model['repo']}/{name}", flush=True)
    try:
        with requests.get(url, headers=headers, stream=True, timeout=(15, 90)) as response:
            response.raise_for_status()
            append = response.status_code == 206
            if append and not response.headers.get("Content-Range", "").startswith(f"bytes {size}-"):
                raise ValueError("The model download range does not match the request.")
            with part.open("ab" if append else "wb") as f:
                for block in response.iter_content(1024 * 1024):
                    control.check()
                    f.write(block)
                    control.note = f"Downloading models · {f.tell() / 1e9:.1f} of {spec['bytes'] / 1e9:.1f} GB"
    except requests.RequestException as exc:
        raise DownloadError("The models could not be downloaded. Check your internet connection and try again. The download will continue where it stopped.") from exc
    finally:
        control.note = None
    if not valid(part, spec):
        part.unlink(missing_ok=True)
        raise ValueError(f"Model verification failed: {name}")
    part.replace(dest)


def resolve(key, local=None, cache=CACHE):
    model = MODELS[key]
    folder = (Path(local).expanduser() if local else cache / key).resolve()
    if local:
        # Optional source is read-only, including when the file is corrupt.
        for name, spec in model["files"].items():
            if not valid(folder / name, spec):
                raise ValueError(f"The local model is missing or does not match the pinned revision: {name}")
    else:
        folder.mkdir(parents=True, exist_ok=True)
        with FileLock(str(folder / ".download.lock")):
            for name, spec in model["files"].items():
                if not valid(folder / name, spec):
                    if os.environ.get("HF_HUB_OFFLINE") == "1":
                        raise ValueError(f"The model file required for offline use is missing: {name}")
                    download(folder, model, name, spec)
    return folder


@contextmanager
def one_edit():
    """Concurrent edits can corrupt an empty Numba cache, which then crashes every later edit."""
    NUMBA.mkdir(parents=True, exist_ok=True)
    lock = FileLock(str(NUMBA / ".edit.lock"))
    while True:
        control.check()
        try:
            lock.acquire(timeout=.5)
            break
        except Timeout:
            control.note = "Waiting for another edit to finish"
    control.note = None
    try:
        yield
    finally:
        lock.release()

"""Fetch only known public weights. User inputs never enter a request."""
import hashlib
import json
import os
from pathlib import Path
from filelock import FileLock

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "data/raw/models"
MODELS = json.loads((ROOT / "configs/product_models.json").read_text())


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
    headers = {"Accept-Encoding": "identity"}
    if size:
        headers["Range"] = f"bytes={size}-"
    print(f"Model indiriliyor: {model['repo']}/{name}", flush=True)
    try:
        with requests.get(url, headers=headers, stream=True, timeout=(15, 90)) as response:
            response.raise_for_status()
            append = response.status_code == 206
            if append and not response.headers.get("Content-Range", "").startswith(f"bytes {size}-"):
                raise ValueError("Modelin indirme aralığı uyuşmuyor.")
            with part.open("ab" if append else "wb") as f:
                for block in response.iter_content(1024 * 1024):
                    f.write(block)
    except requests.RequestException as exc:
        raise RuntimeError(f"{name} indirilemedi. İnternet bağlantısını kontrol edip yeniden dene.") from exc
    if not valid(part, spec):
        part.unlink(missing_ok=True)
        raise ValueError(f"Model doğrulanamadı: {name}")
    part.replace(dest)


def resolve(key, local=None, cache=CACHE):
    model = MODELS[key]
    folder = (Path(local).expanduser() if local else cache / key).resolve()
    if local:
        # Optional source is read-only, including when the file is corrupt.
        for name, spec in model["files"].items():
            if not valid(folder / name, spec):
                raise ValueError(f"Yerel model eksik veya sabit sürümle uyuşmuyor: {name}")
    else:
        folder.mkdir(parents=True, exist_ok=True)
        with FileLock(str(folder / ".download.lock")):
            for name, spec in model["files"].items():
                if not valid(folder / name, spec):
                    if os.environ.get("HF_HUB_OFFLINE") == "1":
                        raise ValueError(f"Çevrimdışı kullanım için model eksik: {name}")
                    download(folder, model, name, spec)
    return folder

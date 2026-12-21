"""Measure the documented cold installation and example, only in a disposable export."""
import json
from pathlib import Path
import subprocess
import time

def size(folder):
    return sum(p.stat().st_size for p in Path(folder).rglob("*") if p.is_file() and not p.is_symlink())

assert not Path(".venv").exists() and not Path("data/raw").exists()
started = time.monotonic()
subprocess.run(["sh","scripts/setup_app.sh"],check=True)
installed = time.monotonic()
subprocess.run([".venv/bin/python","-B","-m","podcast_cut_tr","edit","examples/tipik_ham.wav","--out","reproduction/first"],check=True)
done = time.monotonic()
out = json.loads(Path("reproduction/first/calisma.json").read_text())
metrics=dict(scope="post-hoc product setting",system=out["versions"]["system"],python=out["versions"]["python"],
             package_setup_s=installed-started,first_edit_including_downloads_s=done-installed,
             setup_to_first_output_s=done-started,venv_bytes=size(".venv"),models_bytes=size("data/raw/models"),
             model_payload_bytes=sum(f["bytes"] for r in json.loads(Path("configs/product_models.json").read_text()).values()
                                     for f in r["files"].values()),source_s=out["source"]["seconds"],output_s=out["output_seconds"])
Path("reproduction/first/timing.json").write_text(json.dumps(metrics,indent=2)+"\n")
print(metrics)

"""Additional macOS footprint accounting, independent of all editing decisions."""
import importlib.metadata
from pathlib import Path
from .recut import ROOT

def enrich(work,report):
    layers=importlib.metadata.distributions(path=[str(ROOT/".venv/train-packages")])
    report["versions"]["early_numpy"]=next((d.version for d in layers if d.name=="numpy"),report["versions"]["numpy"])
    footprint=[]
    for r in report["stages"]:
        path=work/(r["stage"]+".log")
        if path.exists():
            value=next((int(s.split()[0]) for s in path.read_text().splitlines() if "peak memory footprint" in s),None)
            if value is not None:
                r["macos_footprint_bytes"]=value
                footprint.append(value)
    report["max_worker_macos_footprint_bytes"]=max(footprint,default=None)
    return report

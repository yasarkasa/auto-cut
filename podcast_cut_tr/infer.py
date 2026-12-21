"""Inference only. Each of the five v1 decisions uses its own frozen threshold."""
import json,sys
from pathlib import Path
import numpy as np
from podcast_cut_tr.recut import ROOT,sha

def frozen():
    cfg=ROOT/"configs/frozen.json"
    if sha(cfg)!=cfg.with_suffix(".sha256").read_text().split()[0]:raise ValueError("frozen.json hash")
    spec=json.loads(cfg.read_text())
    manifest=ROOT/"results/frozen/manifest.json"
    if spec["version"]!="v1" or spec["main"]!="early" or spec["seeds"]!=list(range(5)) or sha(manifest)!=spec["manifest_sha256"]:
        raise ValueError("v1 manifest")
    hashes=json.loads(manifest.read_text())
    for path in [f"results/frozen/seed_{seed}.joblib" for seed in spec["seeds"]]+["scripts/features.py","scripts/v2_core.py"]:
        if sha(ROOT/path)!=hashes[path]:raise ValueError(path)
    return spec

def predict(work):
    import joblib
    sys.path.insert(0,str(ROOT/"scripts"))
    from v2_core import transform,matrix,V1
    spec=frozen()
    names=V1["early"]
    x={k:np.load(work/f"{k}.npy",mmap_mode="r") for k in names}
    n=len(x[names[0]])
    scores=np.empty((n,len(spec["seeds"])))
    thresholds=spec["models"]["early"]["threshold"]
    for j,seed in enumerate(spec["seeds"]):
        obj=joblib.load(ROOT/f"results/frozen/seed_{seed}.joblib")
        model=obj["models"]["early"]
        if obj["seed"]!=seed or model["threshold"]!=thresholds[j] or model["blocks"]!=names:raise ValueError(seed)
        for start in range(0,n,2048):
            ix=slice(start,start+2048)
            z=transform(obj["transforms"],x,None,ix)
            scores[ix,j]=model["model"].predict_proba(matrix(z,names))[:,1]
    if not np.isfinite(scores).all():raise ValueError("nonfinite probability")
    np.save(work/"scores.npy",scores)

if __name__=="__main__":predict(Path(sys.argv[1]))

"""Choose one release by mean clean dev123 early CPM only, then fit all dev."""
import csv
import hashlib
import json
import time
from pathlib import Path
from statistics import mean, median

import joblib
import numpy as np

from dev_data import EPS, csv_out
from v2_core import V1, V2, SEEDS, M, choices, fit_blocks, fit_model, load_dev, matrix, runtime

FROZEN = Path("configs/frozen.json")
DEST = Path("results/frozen")
SYSTEMS = ("early","audio","text")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def scores(version):
    path = Path("results")/version/"eval/dev123/scores_dev.csv"
    meta = json.loads(path.with_suffix(".meta.json").read_text())
    assert meta["episodes"]==list(EPS) and meta["split"]=="dev"
    selected = [r for r in csv.DictReader(path.read_text().splitlines())
                if r["system"]=="early" and r["condition"]=="clean"]
    assert sorted(int(r["seed"]) for r in selected)==list(SEEDS)
    return mean(float(r["corrections_per_10min"]) for r in selected)


def verify():
    assert digest(FROZEN)==FROZEN.with_suffix(".sha256").read_text().split()[0]
    config = json.loads(FROZEN.read_text())
    index = DEST/"manifest.json"
    assert digest(index)==config["manifest_sha256"]
    for file, sha in json.loads(index.read_text()).items():
        assert digest(Path(file))==sha,file
    return config


def main():
    start = time.perf_counter()
    if FROZEN.exists():
        raise FileExistsError("Freeze already exists")
    DEST.mkdir(parents=True,exist_ok=True)
    metric = {v:scores(v) for v in ("v1","v2")}
    version = min(metric,key=metric.get)
    spec = V1 if version=="v1" else V2
    params = choices(version)
    units,ids,keys,ep,y,features = load_dev(version)
    all_rows = np.ones(len(y),bool)
    columns = Path("results")/version/"columns.json"
    paths = [columns,Path("results")/version/"dev/fold_choices.csv",
             *[Path("results")/v/"eval/dev123/scores_dev.csv" for v in metric],
             Path("scripts/features.py"),Path("scripts/v2_core.py"),Path("scripts/freeze_dev.py")]
    if version=="v2":
        paths.append(Path("scripts/features_v2.py"))
    settings = {k:dict(C=[],threshold=[]) for k in SYSTEMS}
    for seed in SEEDS:
        blocks, x = fit_blocks(features,all_rows,keys,ep,y,seed)
        models = {}
        for k in SYSTEMS:
            cs,ts = zip(*(params[k,seed,held] for held in EPS))
            c,t = median(cs),median(ts)
            settings[k]["C"].append(c)
            settings[k]["threshold"].append(t)
            model = fit_model(matrix(x,spec[k]),y,c)
            assert np.isfinite(model.coef_).all()
            models[k] = dict(model=model,blocks=spec[k],threshold=t)
        file = DEST/f"seed_{seed}.joblib"
        joblib.dump(dict(version=version,seed=seed,transforms=blocks,models=models),file,compress=1)
        package = joblib.load(file)
        for k in SYSTEMS:
            for field in ("coef_","intercept_"):
                assert np.array_equal(getattr(package["models"][k]["model"],field),
                                      getattr(models[k]["model"],field))
        paths.append(file)
    index = DEST/"manifest.json"
    index.write_text(json.dumps({str(p):digest(p) for p in paths},indent=2)+"\n")
    config = dict(version=version, selection="min mean early dev123 corrections/10min, tie v1",
                  dev123_cpm={v:round(m,8) for v,m in metric.items()},
                  main="early",practical="cutback+early",unimodal=["audio","text"],
                  train=list(EPS),n_train=len(units),seeds=list(SEEDS),
                  parameters="median across three LORO folds per seed",
                  models=settings,practical_rule="Cutback OR early",
                  target_m=M if version=="v2" else None,manifest_sha256=digest(index))
    # One line per field so the release can be shown verbatim.
    FROZEN.write_text("{\n"+",\n".join("  "+json.dumps(k)+": "+json.dumps(v)
                         for k,v in config.items())+"\n}\n")
    FROZEN.with_suffix(".sha256").write_text(digest(FROZEN)+"  "+str(FROZEN)+"\n")
    assert verify()==config
    runtime("freeze",start)
    print(FROZEN.read_text(),FROZEN.with_suffix(".sha256").read_text())


if __name__=="__main__":
    main()


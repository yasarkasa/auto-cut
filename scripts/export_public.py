"""Build text-free public inputs, using only previously saved local artifacts."""
import csv, gzip, hashlib, json, math, shutil, wave
from pathlib import Path
import numpy as np

PUB=Path("data/public")
R=Path("post-hoc/results/review")
FIELDS="cand_id episode speaker src_start_s src_end_s dur_s kind label ambiguous in_content_cut split".split()
def rows(p):
    with open(p,encoding="utf-8") as f:yield from map(json.loads,f)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def pack(p,raw):
    p.parent.mkdir(exist_ok=True,parents=True)
    with p.open("wb") as f,gzip.GzipFile(filename="",mode="wb",fileobj=f,mtime=0,compresslevel=5) as z:z.write(raw)
def export(split,units,files):
    ids={}
    with (PUB/f"units_{split}.jsonl").open("w",encoding="utf-8") as f:
        for i,u in enumerate(rows(units)):
            assert u["cand_id"] not in ids and u["split"]==("dev" if split=="dev" else "test")
            ids[u["cand_id"]]=i
            print(json.dumps({k:u[k] for k in FIELDS},ensure_ascii=False,separators=(",",":")),file=f)
    for p in files:
        entries=[]
        for r in rows(p):
            if not entries:
                header=[r["system_id"],r["condition_id"],r["seed"]]
            assert header==[r["system_id"],r["condition_id"],r["seed"]]
            assert r["pred"]==int(r["score"]>=r["threshold"])
            entries.append([ids[r["cand_id"]],r["score"],r["threshold"],r["pred"]])
        out=PUB/"predictions"/split/header[1]/(p.stem+".json.gz")
        pack(out,json.dumps([header,entries],separators=(",",":"),allow_nan=False).encode())
    print(split,len(ids),len(files),flush=True)
    return len(ids)
def main():
    PUB.mkdir(parents=True,exist_ok=True)
    R.mkdir(parents=True,exist_ok=True)
    test=Path("results/test/predictions")
    verified=json.loads(Path("results/test/predictions.sha256.json").read_text())
    for p,d in verified.items():assert sha(Path(p))==d,p
    n=export("test","data/derived/test/units_all.jsonl",sorted(test.glob("*/*.jsonl")))
    export("dev","data/derived/dev/units_dev.jsonl",sorted(Path("results/v1/predictions").glob("*.jsonl")))
    for ep in ("mecra4","poser0","poser2bonus"):
        src=Path("results/deploy/private")/ep
        export(ep,src/"candidates.jsonl",[src/"predictions.jsonl"])
    for p in sorted((test/"shuffles").glob("*.npz")):
        with np.load(p,allow_pickle=False) as blob:
            pred=blob["pred"]
            assert pred.shape==(100,n)
            pack(PUB/"shuffled"/(p.stem+".bits.gz"),np.packbits(pred,axis=1,bitorder="little").tobytes())
    sizes=[]
    for p in sorted(Path("results/frozen").glob("seed_*.joblib")):
        assert p.stat().st_size<50_000_000
        sizes.append((str(p),p.stat().st_size,sha(p)))
    assert len(sizes)==5
    Path("examples").mkdir(exist_ok=True)
    for name in ["ham","eren","urun"]:
        src=Path("results/deploy/demo")/f"tipik_{name}.wav"
        with wave.open(str(src)) as audio:
            assert 0<audio.getnframes()<=60*audio.getframerate()
        p=Path("examples")/src.name
        shutil.copyfile(src,p)
        assert sha(src)==sha(p)
        sizes.append((str(p),p.stat().st_size,sha(p)))
    with (R/"artifacts.csv").open("w") as f:
        csv.writer(f,lineterminator="\n").writerows([["path","bytes","sha256"],*sizes])
    (PUB/"SHA256SUMS").write_text("".join(f"{sha(p)}  {p}\n" for p in sorted(PUB.rglob("*")) if p.is_file() and p.suffix in (".jsonl",".gz")))
if __name__=="__main__":main()

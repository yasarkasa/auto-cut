"""Audio-free verification from saved decisions. Python standard library only."""
import argparse, csv, gzip, hashlib, json, math, os, random, statistics, subprocess, sys
from pathlib import Path
from collections import defaultdict

PUBLIC=Path("data/public")
OUTPUT=Path("reproduction")
SYSTEMS=["early","audio","early_no_bert","late","early_no_ssl","text","rule_dur","text_lex_only","rule_filler"]

def read(path):
    with open(path,encoding="utf-8") as f:return list(csv.DictReader(f))

def save(path,records):
    path=Path(path)
    path.parent.mkdir(exist_ok=True,parents=True)
    with path.open("w",newline="",encoding="utf-8") as f:
        writer=csv.DictWriter(f,records[0],lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)

def check():
    for line in (PUBLIC/"SHA256SUMS").read_text().splitlines():
        h,p=line.split("  ",1)
        if hashlib.sha256(Path(p).read_bytes()).hexdigest()!=h:raise ValueError(p)

def units(split):
    with (PUBLIC/f"units_{split}.jsonl").open(encoding="utf-8") as f:
        return [json.loads(line) for line in f]

def runs(split="test",condition="clean"):
    for file in sorted((PUBLIC/"predictions"/split/condition).glob("*.json.gz")):
        with gzip.open(file,"rt",encoding="utf-8") as f:
            (name,cond,seed),values=json.load(f)
        assert condition==cond
        yield name,seed,values

def usable(u):
    return u["label"] in (0,1) and not u["ambiguous"] and not u["in_content_cut"]

def bootstrap(counts,seconds,window=180):
    """All systems share every sampled source window. Average errors over seeds first."""
    n=math.ceil(seconds/window)
    secs=[min(window,seconds-i*window) for i in range(n)]
    rng=random.Random(0)
    samples={key:[] for key in counts}
    for _ in range(2000):
        ix=[rng.randrange(n) for _ in range(n)]
        duration=sum(secs[i] for i in ix)
        for key,values in counts.items():
            samples[key].append(600*sum(values[i] for i in ix)/duration)
    return {k:(sum(counts[k])*600/seconds,sorted(v)[49],sorted(v)[1949]) for k,v in samples.items()}

def window_errors(us,values,seconds,window=180):
    bins=[0]*math.ceil(seconds/window)
    for i,_,_,p in values:
        u=us[i]
        if usable(u):bins[int(u["src_start_s"]//window)]+=int(p!=u["label"])
    return bins

def aggregate(us,errors,seconds,dest):
    means={k:[statistics.mean(v) for v in zip(*seq)] for k,seq in errors.items()}
    means["early-audio"]=[x-y for x,y in zip(means["early"],means["audio"])]
    expected={r["system"]:r for r in read("post-hoc/results/test.csv") if r["split"]=="all"}
    paired=next(r for r in read("post-hoc/results/paired.csv") if r["split"]=="all" and r["reference"]=="audio")
    calc=bootstrap(means,seconds)
    out=[]
    for key in SYSTEMS+["early-audio","cutback","cutback+early"]:
        ref=paired if key=="early-audio" else expected[key]
        fields=["difference" if key=="early-audio" else "cpm","low","high"]
        assert all(math.isclose(v,float(ref[k]),abs_tol=1e-9,rel_tol=0) for k,v in zip(fields,calc[key])),key
        value,l,h=calc[key]
        print(f"{key:18s} {value:10.6f}  [{l:.6f}, {h:.6f}]")
        out.append(dict(system=key,cpm=value,low=l,high=h))
    save(dest/"section_6_2.csv",out)

def run(split):
    check()
    us=units(split)
    dest=OUTPUT/split
    folder=dest/"predictions"
    folder.mkdir(parents=True,exist_ok=True)
    cond="clean" if split in ("test","dev") else "mono"
    durations=Path("configs/episode_durations.json") if cond=="clean" else Path(f"results/deploy/eval/{split}/duration.json")
    errors=defaultdict(list)
    filenames=[]
    seconds=json.loads(durations.read_text()).get("mecra4")
    for name,seed,data in runs(split,cond):
        if split=="dev" and name.startswith("cutback"):continue
        assert all(i>=0 and int(score>=threshold)==pred for i,score,threshold,pred in data)
        path=folder/f"{name}_{cond}_{seed}.jsonl"
        filenames.append(str(path))
        with path.open("w") as f:
            for i,s,t,p in data:
                print(json.dumps(dict(cand_id=us[i]["cand_id"],system_id=name,condition_id=cond,
                      seed=seed,score=s,threshold=t,pred=p),separators=(",",":")),file=f)
        if split=="test":errors[name].append(window_errors(us,data,seconds))
    cohort="dev" if split=="dev" else "test"
    ref="audio|clean|seed0" if split=="dev" else "cutback|clean|seed0"
    common=["--candidates",str(PUBLIC/f"units_{split}.jsonl"),"--pred",*filenames]
    for script,opts in [("check_leakage",["--feature-columns","results/v1/columns.json"]),
                        ("score",["--split",cohort,"--durations",str(durations),"--out",str(dest),
                                  "--reference",ref,"--boot","2000","--seed","0"])]:
        subprocess.run([sys.executable,"-B",f"evaluation/{script}.py",*common,*opts],check=True)
    expected={"dev":"results/eval/dev/dev123","test":"results/test/eval/all/clean"}.get(split,f"results/deploy/eval/{split}")
    fn=f"scores_{cohort}.csv"
    actual=read(dest/fn)
    baseline=read(Path(expected)/fn)
    assert len(actual)==len(baseline)
    for a,b in zip(actual,baseline):
        for k in b:
            if a[k]!=b[k]:
                assert math.isclose(float(a[k]),float(b[k]),rel_tol=1e-12,abs_tol=1e-12),(k,a[k],b[k])
    print(f"{split}: {len(actual)} scorer rows verified")
    if split=="test":aggregate(us,errors,seconds,dest)

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("split",choices=["test","dev","mecra4","poser0","poser2bonus"])
    run(parser.parse_args().split)

"""Run a single-channel edit without Premiere, evaluation data or Cutback."""
import argparse,contextlib,importlib.metadata,json,os,platform,resource,sys,tempfile,time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from . import __version__
from .recut import ROOT,recut,save,sha,call
from .infer import frozen
from .telemetry import enrich
from .render import plan,render,cuts_csv
from .blocks import units

def worker(work,stage):
    env=dict(os.environ,HF_HUB_OFFLINE="1",NUMBA_CACHE_DIR=str(ROOT/".venv/numba"),
             PYTHONDONTWRITEBYTECODE="1",OMP_NUM_THREADS="3",VECLIB_MAXIMUM_THREADS="4")
    env["PYTHONPATH"]=str(ROOT)
    module="blocks"
    if stage=="early":
        module="infer"
        env["PYTHONPATH"]+=os.pathsep+str(ROOT/".venv/train-packages")
    cmd=[sys.executable,"-B","-m","podcast_cut_tr."+module]
    if stage!="early":cmd.append(stage)
    return call([*cmd,str(work)],work,stage,env)[0]

def edit(source,out,audit=None):
    started=time.perf_counter()
    spec=frozen()
    settings=ROOT/"configs/pause.json"
    pause=json.loads(settings.read_text())
    source=source.resolve(strict=True)
    out=out.resolve()
    out.mkdir(exist_ok=True,parents=True)
    files=["kurgu.wav","kesimler.csv","calisma.json"]
    if any((out/name).resolve()==source or ((out/name).exists() and (out/name).samefile(source)) for name in files):
        raise ValueError("Girdi dosyası çıktı olamaz")
    with contextlib.ExitStack() as stack:
        tmp=Path(stack.enter_context(tempfile.TemporaryDirectory(dir=out)))
        work=audit.resolve() if audit else tmp
        cached=(work/"asr.json").exists()
        report=recut(source,work)
        source_info=report["source"]
        records=report["records"]
        def measure(stage,t):
            records.append(dict(stage=stage,elapsed_s=time.perf_counter()-t,
                                peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss))
        asr_s=sum(r["elapsed_s"] for r in records)
        t=time.perf_counter()
        data=units(work)
        measure("units",t)
        thresholds=spec["models"]["early"]["threshold"]
        if data:
            with ThreadPoolExecutor(max_workers=2) as pool:
                pros=pool.submit(worker,work,"prosody")
                records.extend([worker(work,"bert"),worker(work,"xlsr"),pros.result()])
            records.append(worker(work,"early"))
            scores=np.load(work/"scores.npy")
            for u,v in zip(data,scores,strict=True):
                votes=int((v>=thresholds).sum())
                u.update(score=float(v.mean()),seed_scores=v.tolist(),votes=votes,pred=int(votes>=3))
        if audit:
            with (work/"decisions.jsonl").open("w") as f:
                for u in data:print(json.dumps(u,ensure_ascii=False),file=f)
        t=time.perf_counter()
        edits,kept=plan(data,source_info,pause)
        measure("pause",t)
        t=time.perf_counter()
        timeline,frames=render(source,tmp/files[0],kept,source_info["rate"])
        cuts_csv(tmp/files[1],edits)
        if audit:save(work/"timeline.json",timeline)
        measure("render",t)
        duration=source_info["seconds"]
        for r in records:r["rtf"]=r["elapsed_s"]/duration
        elapsed=time.perf_counter()-started
        wall=elapsed+(asr_s if cached else 0)
        versions={name:importlib.metadata.version(name) for name in
                  ("numpy","torch","transformers","librosa","scikit-learn","soundfile","soxr")}
        versions.update(python=platform.python_version(),system=platform.platform(),podcast_cut_tr=__version__,
                        recut="Recut Türkçe / large-v3-turbo",frozen=spec["version"])
        summary=dict(input=source.name,source=source_info,versions=versions,asr=report["key"],
            model="early",seeds=spec["seeds"],thresholds=thresholds,decision=">=3 votes using per-seed thresholds",
            score="mean seed probability",frozen_sha256=sha(ROOT/"configs/frozen.json"),pause_sha256=sha(settings),
            pause_target_s=pause["target_s"],pause_upper_s=pause["upper_s"],crossfade_ms=10,
            units=len(data),early_cuts=sum(u["pred"] for u in data),pause_cuts=sum(r["reason"]=="pause" for r in edits),
            output_seconds=frames/source_info["rate"],output_frames=frames,output_channels=1,
            elapsed_s=wall,invocation_s=elapsed,asr_precomputed=cached,rtf=wall/duration,
            peak_rss_bytes=max(r["peak_rss_bytes"] for r in records),
            memory_scope="largest per-process RSS, not summed across concurrent workers",
            stages=records)
        save(tmp/files[2],enrich(work,summary))
        for name in files:(tmp/name).replace(out/name)
        print(out/files[0],summary["output_seconds"],"s",flush=True)
        return summary

def main():
    p=argparse.ArgumentParser(prog="python -m podcast_cut_tr")
    sub=p.add_subparsers(dest="command",required=True)
    cmd=sub.add_parser("edit",help="Tek karışık WAV dosyasını kurgula")
    cmd.add_argument("source",type=Path)
    cmd.add_argument("--out",required=True,type=Path)
    cmd.add_argument("--audit",type=Path,help="İsteğe bağlı denetim ve döküm dizini")
    args=p.parse_args()
    edit(args.source,args.out,args.audit)

if __name__=="__main__":main()

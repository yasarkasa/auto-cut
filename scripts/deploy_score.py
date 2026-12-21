"""Independent usage-condition scoring. Never trains or calls model code."""
import json,csv,subprocess
from pathlib import Path
import numpy as np
import soundfile as sf
from deploy_asr import JOBS,R,ROOT
from deploy_pause import projected,pauses,stats,me_clips
from dev_data import rows,dump,csv_out
from build_units import Cuts,TICKS,outcome
from build_candidates import complement
from podcast_cut_tr.recut import sha,save

def read(p):
    with p.open() as f:return list(csv.DictReader(f))

def label(ep,units,sec):
    if ep=="mecra4":
        tracks=me_clips(ep)
        mic={sp:np.memmap(ROOT/f"data/derived/asr/work/mecra4_{sp}.f32",mode="r",dtype="<f4") for sp in tracks}
    else:
        tracks={"mix":rows(R/"private"/(ep+"_clips.jsonl"))}
    removed={sp:Cuts(list(complement([(c["src_start_tick"],c["src_end_tick"]) for c in clips],round(sec*TICKS)))) for sp,clips in tracks.items()}
    out=[]
    for u in units:
        a=u["src_start_s"];b=u["src_end_s"]
        level={}
        if ep=="mecra4":
            for sp,signal in mic.items():
                clip=signal[round(a*16000):round(b*16000)]
                level[sp]=float(10*np.log10(1e-18+np.sum(clip**2,dtype=np.float64)/max(1,round(b*16000)-round(a*16000))))
            dominant=max(level,key=level.get)
        else:dominant="mix"
        y,amb,content=outcome(round(a*TICKS),round(b*TICKS),removed[dominant])
        out.append(dict(episode=ep,cand_id=ep+"_"+u["cand_id"],speaker=dominant,src_start_s=a,src_end_s=b,
            dur_s=u["dur_s"],kind=u["kind"],text=u["text"],label=y,ambiguous=amb,in_content_cut=content,
            split="test",mic_dbfs=level))
    return out,tracks

def cli(args,log):
    cmd=["python3",*map(str,args)]
    p=subprocess.run(cmd,cwd=ROOT,text=True,capture_output=True)
    log.write_text(json.dumps(cmd)+"\n"+p.stdout+p.stderr)
    print(p.stdout.strip(),flush=True)
    p.check_returncode()

def process(ep):
    work=R/"private"/ep
    product=R/ep
    dest=R/"eval"/ep
    dest.mkdir(parents=True,exist_ok=True)
    info=json.loads((product/"calisma.json").read_text())
    assert info["frozen_sha256"]==sha(ROOT/"configs/frozen.json")
    assert info["pause_sha256"]==sha(ROOT/"configs/pause.json")
    duration=info["source"]["seconds"]
    data=rows(work/"decisions.jsonl")
    edits=read(product/"kesimler.csv")
    timeline=json.loads((work/"timeline.json").read_text())
    with sf.SoundFile(product/"kurgu.wav") as stream:
        assert stream.frames==info["output_frames"] and stream.channels==1
        assert stream.frames==info["source"]["frames"]-sum(int(e["end_frame"])-int(e["start_frame"]) for e in edits)-sum(c["crossfade_frames"] for c in timeline)
        peak=max(float(np.max(abs(x))) for x in stream.blocks(480000))
        assert 0<peak<=1
    labels,tracks=label(ep,data,duration)
    removed_ids={e["cand_id"] for e in edits if e["reason"]!="pause"}
    preds=[]
    for u,v in zip(data,labels,strict=True):
        assert (u["cand_id"] in removed_ids)==bool(u["pred"])
        assert u["votes"]==sum(p>=t for p,t in zip(u["seed_scores"],info["thresholds"],strict=True))
        preds.append(dict(cand_id=v["cand_id"],system_id="early",condition_id="mono",modalities=["audio","text"],
                        seed=0,score=u["votes"]/len(info["seeds"]),threshold=.5,pred=u["pred"],ensemble_seeds=info["seeds"]))
    candidates=work/"candidates.jsonl";predfile=work/"predictions.jsonl"
    dump(candidates,labels);dump(predfile,preds)
    save(dest/"duration.json",{ep:duration})
    cli(["evaluation/check_leakage.py","--candidates",candidates,"--feature-columns","results/v1/columns.json",
         "--pred",predfile],dest/"check.log")
    cli(["evaluation/score.py","--split","test","--boot","2000","--seed","0","--candidates",candidates,
         "--durations",dest/"duration.json","--pred",predfile,"--out",dest],dest/"score.log")
    score,=read(dest/"scores_test.csv")
    final=next(r for r in read(ROOT/"results/data/final_sequence_check.csv" if ep=="mecra4" else R/"final_sequence_check.csv") if r["episode"]==ep)
    editor=float(final["timeline_s"])
    pauses_by_version={"raw":pauses([(r["src_start_s"],r["src_end_s"]) for r in data if r["kind"]=="word"]),
                "editor":pauses(projected(labels,tracks)),
                "product":pauses(projected(data,{"mix":timeline}))}
    pd=[stats(ep,k,g) for k,g in pauses_by_version.items()]
    csv_out(dest/"pauses.csv",pd)
    summary=dict(episode=ep,units=len(labels),ambiguous=sum(u["ambiguous"] for u in labels),
        content=sum(u["in_content_cut"] for u in labels),n=score["n"],true_cut=sum(u["label"]==1 for u in labels),
        fp=score["restore"],fn=score["recut"],cpm=score["corrections_per_10min"],low=score["cpm_ci_low"],
        high=score["cpm_ci_high"],f1=score["f1_pos"],accuracy=score["accuracy"],raw_s=duration,editor_s=editor,
        published_s=final["published_s"],product_s=info["output_seconds"],ratio=info["output_seconds"]/editor,
        model_cuts=info["early_cuts"],pause_cuts=info["pause_cuts"],elapsed_s=info["elapsed_s"],
        rtf=info["rtf"],peak_rss_MiB=info["peak_rss_bytes"]/2**20,peak_amplitude=peak,
        fade_s=sum(c["crossfade_frames"] for c in timeline)/info["source"]["rate"],
        pause_removed_s=sum(float(e["end_s"])-float(e["start_s"]) for e in edits if e["reason"]=="pause"),
        early_removed_s=sum(float(e["end_s"])-float(e["start_s"]) for e in edits if e["reason"]!="pause"))
    assert int(score["n"])+summary["ambiguous"]+summary["content"]==len(data)
    csv_out(dest/"summary.csv",[summary])
    print(summary,flush=True)

def collect():
    csv_out(R/"summary.csv",[read(R/f"eval/{ep}/summary.csv")[0] for ep in JOBS])
    csv_out(R/"pauses.csv",[r for ep in JOBS for r in read(R/f"eval/{ep}/pauses.csv")])

if __name__=="__main__":
    import sys
    for ep in sys.argv[1:] or JOBS:process(ep)
    if all((R/f"eval/{ep}/summary.csv").exists() for ep in JOBS):collect()

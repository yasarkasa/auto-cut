"""Private-input post-hoc stress checks. The published labels and decisions are read-only."""
import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import numpy as np
from reproduce import read,save,units,usable,runs
from build_candidates import complement
from build_units import TICKS,Cuts,outcome
from deploy_pause import me_clips
from dev_data import rows
D=Path("post-hoc/results/review")
def stress():
    diagnostics=[]
    for row in read("results/deploy/summary.csv"):
        ep=row["episode"];sec=float(row["raw_s"]);data=units(ep)
        (_,_,decisions),=runs(ep,"mono")
        pred={i:p for i,_,_,p in decisions}
        tracks=me_clips(ep) if ep=="mecra4" else {"mix":rows(Path(f"results/deploy/private/{ep}_clips.jsonl"))}
        edits={s:Cuts(list(complement([(c["src_start_tick"],c["src_end_tick"]) for c in g],round(sec*TICKS)))) for s,g in tracks.items()}
        for ms in (-40,0,40):
            changed=lost=gained=errors=n=0
            for i,u in enumerate(data):
                a=round((u["src_start_s"]+ms/1000)*TICKS)
                b=round((u["src_end_s"]+ms/1000)*TICKS)
                y=outcome(a,b,edits[u["speaker"]])[0]
                if y is not None:
                    n+=1;errors+=pred[i]!=y
                    if not usable(u):gained+=1
                    elif y!=u["label"]:changed+=1
                elif usable(u):lost+=1
            if not ms:assert n==int(row["n"]) and errors==int(row["fp"])+int(row["fn"]) and changed+lost+gained==0
            diagnostics.append(dict(episode=ep,shift_ms=ms,n=n,changed=changed,dropped=lost,added=gained,errors=errors,cpm=600*errors/sec))
    save(D/"alignment.csv",diagnostics)
    # Characterize the label boundary, avoiding a transcript export.
    measures=[]
    raw={s:np.memmap(f"data/derived/asr/work/mecra4_{s}.f32",mode="r",dtype="<f4") for s in ("Eren","Semih")}
    levels={r["speaker"]:float(r["threshold_dbfs"]) for r in read("results/test/energy_thresholds.csv")}
    for group in ("long_cut","long_keep","short_cut","short_keep"):
        silence=[]
        for u in units("test"):
            if not usable(u) or u["kind"]!="word":continue
            if (u["dur_s"]>=1)!=group.startswith("long") or bool(u["label"])!=group.endswith("cut"):continue
            speaker=u["speaker"]
            x=raw[speaker][round(16000*u["src_start_s"]):round(16000*u["src_end_s"])]
            a=x[:len(x)//160*160].reshape(-1,160)
            if not len(a):continue
            silence.append(float((np.mean(a**2,axis=1)<10**(levels[speaker]/10)).mean()))
        measures.append(dict(group=group,words=len(silence),median_quiet_fraction=np.median(silence),majority_quiet=sum(q>=.5 for q in silence)))
    save(D/"word_energy.csv",measures)
    for f in ["alignment","word_energy"]:print((D/(f+".csv")).read_text())
if __name__=="__main__":stress()

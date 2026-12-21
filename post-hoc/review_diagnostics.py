"""Post-hoc diagnostics on archived predictions only. Never writes model parameters."""
import json,sys,statistics as st,math,collections
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from reproduce import read,save,units,runs,usable,bootstrap,window_errors,check
ROOT=Path("post-hoc/results/review") if "--private" in sys.argv else Path("reproduction/review")
def diagnostics():
    check()
    us=units("test")
    ids=[i for i,r in enumerate(us) if usable(r)]
    sec=json.loads(Path("configs/episode_durations.json").read_text())["mecra4"]
    models={(s,z):{i:(v,t,p) for i,v,t,p in data if usable(us[i])} for s,z,data in runs() if s in ("early","audio")}
    y={i:us[i]["label"] for i in ids}
    errors=collections.defaultdict(list)
    sizes=[];details=[]
    def observe(name,seed,pred):
        assert pred<=set(ids)
        tp=sum(y[i] for i in pred)
        fp=len(pred)-tp;fn=sum(y.values())-tp
        errors[name].append({i:int(y[i]!=(i in pred)) for i in ids})
        return dict(seed=seed,system=name,proposed=len(pred),tp=tp,fp=fp,fn=fn,cpm=(fp+fn)*600/sec)
    for seed in range(5):
        e={i for i in ids if models["early",seed][i][2]}
        k=len(e)
        for s in ("early","audio"):
            scores=models[s,seed]
            fixed={i for i in ids if scores[i][2]}
            rank=sorted(ids,key=lambda i:(-scores[i][0],us[i]["cand_id"]))
            assert scores[rank[k-1]][0]>scores[rank[k]][0]
            if s=="early":assert e==set(rank[:k])
            details.append(observe(s,seed,fixed))
            if s=="audio":details.append(observe("audio_at_early_count",seed,set(rank[:k])))
    save(ROOT/"equal_count.csv",details)
    for name,seq in errors.items():
        summary={key:st.mean(d[key] for d in details if d["system"]==name) for key in ("proposed","tp","fp","fn","cpm")}
        sizes.append(dict(system=name,**summary))
    save(ROOT/"mean_counts.csv",sizes)
    mean={s:{i:st.mean(e[i] for e in seq) for i in ids} for s,seq in errors.items()}
    differences=[]
    for width in (60,180,300):
        windows={}
        for other in ("audio","audio_at_early_count"):
            bins=[0]*math.ceil(sec/width)
            for i in ids:bins[int(us[i]["src_start_s"]//width)]+=mean["early"][i]-mean[other][i]
            windows[other]=bins
        for s,(point,lo,hi) in bootstrap(windows,sec,width).items():
            differences.append(dict(window_s=width,windows=len(windows[s]),system="early",reference=s,delta=point,low=lo,high=hi))
    save(ROOT/"sensitivity.csv",differences)
    for seed in range(5):
        assert [r["proposed"] for r in details if r["seed"]==seed and r["system"]!="audio"].count(details[3*seed]["proposed"])==2
    folds=read("results/dev/fold_choices.csv")
    spec=json.loads(Path("configs/frozen.json").read_text())
    paired=[]; thresholds=[]
    for ep in ("mecra1","mecra2","mecra3","median"):
        values=[]
        for seed in range(5):
            v={}
            for s in ("early","audio"):
                group=[r for r in folds if int(r["seed"])==seed and r["system"]==s]
                assert len(group)==3
                assert all("mecra4" not in r["train"] and r["held_out"] not in r["train"] for r in group)
                for key in ("threshold","C"):
                    assert st.median(float(r[key]) for r in group)==spec["models"][s][key][seed]
                v[s]=spec["models"][s]["threshold"][seed] if ep=="median" else float(next(r for r in group if r["held_out"]==ep)["threshold"])
            values.append(dict(held=ep,seed=seed,**v,diff=v["early"]-v["audio"]))
        paired.extend(values)
        thresholds.append(dict(held=ep,**{s:st.mean(row[s] for row in values) for s in ("early","audio","diff")},
                          min_diff=min(r["diff"] for r in values),max_diff=max(r["diff"] for r in values)))
    save(ROOT/"thresholds.csv",paired)
    save(ROOT/"threshold_means.csv",thresholds)
    short=[]
    for name,test in [("all",lambda d:True),("under_1s",lambda d:d<1),("at_most_1s",lambda d:d<=1)]:
        ix=[i for i in ids if test(us[i]["dur_s"])]
        counts={"early":sum(mean["early"][i] for i in ix),"audio":sum(mean["audio"][i] for i in ix),"none":sum(y[i] for i in ix)}
        short.append(dict(subset=name,units=len(ix),cuts=counts["none"],**{s:n*600/sec for s,n in counts.items()}))
    save(ROOT/"short_units.csv",short)
    for fname in ("mean_counts","sensitivity","threshold_means","short_units"):print((ROOT/f"{fname}.csv").read_text())

def long_private():
    # Only aggregate attributes leave the private workspace.
    import numpy as np
    from build_units import Cuts,TICKS,outcome
    from build_candidates import removed
    from dev_data import rows,clean
    ep="mecra4"
    cfg=json.loads(Path("configs/episodes.yaml").read_text())[ep]
    edits=rows(Path("data/derived/edits/mecra4.jsonl"))
    cuts={sp:Cuts(removed(edits,cfg["final"],src,round(cfg["raw_seconds"][sp]*TICKS))) for sp,src in cfg["sources"].items()}
    data=rows(Path("data/derived/test/units_all.jsonl"))
    for r in data:
        c=cuts[r["speaker"]]
        a,b=[round(r[k]*TICKS) for k in ("src_start_s","src_end_s")]
        assert (r["label"],r["ambiguous"],r["in_content_cut"])==outcome(a,b,c)
        r["span"]=max([(z-x)/TICKS for x,z in c.ranges if z>a and x<b]+[0])
        r["frac"]=c.overlap(a,b)[0]/(b-a)
    out=[];kinds=[]
    for scope,cmp in [("ge1",lambda d:d>=1),("gt1",lambda d:d>1),("eq1",lambda d:d==1),("lt1",lambda d:d<1)]:
        group=[u for u in data if cmp(u["dur_s"])]
        eligible=[u for u in group if usable(u)]
        cut=[u for u in eligible if u["label"]]
        spans=[u["span"] for u in cut]
        durs=[u["dur_s"] for u in eligible]
        out.append(dict(group=scope,total=len(group),ambig=sum(u["ambiguous"] for u in group),content=sum(u["in_content_cut"] for u in group),
            scored=len(eligible),cuts=len(cut),rate=len(cut)/len(eligible),p50=st.median(durs),p90=np.percentile(durs,90),maximum=max(durs),
            full=sum(u["frac"]==1 for u in cut),span_median=st.median(spans),span_lt5=sum(x<5 for x in spans),
            span_5_to_9=sum(5<=x<9 for x in spans),span_9_to_10=sum(9<=x<10 for x in spans),span_ge10=sum(x>=10 for x in spans)))
        for kind in ("word","voiced_gap"):
            sub=[r for r in eligible if r["kind"]==kind]
            if not sub:continue
            tokens=collections.Counter(clean(u["text"]) for u in sub) if kind=="word" else {}
            kinds.append(dict(group=scope,kind=kind,count=len(sub),cuts=sum(u["label"] for u in sub),
                               Eren=sum(u["speaker"]=="Eren" for u in sub),types=len(tokens),p50=st.median(u["dur_s"] for u in sub),
                               p90=np.percentile([u["dur_s"] for u in sub],90),longest=max(u["dur_s"] for u in sub),
                               repeated_types=" | ".join(f"{t} ({n})" for t,n in tokens.most_common(8) if n>1) if tokens else ""))
    save(ROOT/"long_spans.csv",out);save(ROOT/"long_kinds.csv",kinds)
    for fname in ("long_spans","long_kinds"):print((ROOT/f"{fname}.csv").read_text())

if __name__=="__main__":
    diagnostics()
    if "--private" in sys.argv:long_private()

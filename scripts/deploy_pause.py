"""Descriptive estimate of post-edit interword silences. Use only MECRA 1–3."""
import json,bisect
from pathlib import Path
import numpy as np
from deploy_asr import R,ROOT
from dev_data import rows,csv_out
from podcast_cut_tr.recut import save

def me_clips(ep):
    cfg=json.loads((ROOT/"configs/episodes.yaml").read_text())[ep]
    edits=rows(ROOT/f"data/derived/edits/{ep}.jsonl")
    return {sp:[r for r in edits if r["source"]==src and all(r[k]==v for k,v in cfg["final"].items())]
            for sp,src in cfg["sources"].items()}

def projected(words,tracks):
    # Intersect word support with timeline clips, including the retained part of boundary words.
    from collections import defaultdict
    result=[]
    groups=defaultdict(list)
    for w in words:
        if w["kind"]=="word":groups[w["speaker"]].append(w)
    for sp,group in groups.items():
        group.sort(key=lambda w:w["src_end_s"])
        ends=[w["src_end_s"] for w in group]
        for c in tracks[sp]:
            l=c["src_start_s"]
            h=min(c["src_end_s"],l+c["timeline_end_s"]-c["timeline_start_s"])
            delta=c["timeline_start_s"]-l
            for j in range(bisect.bisect_right(ends,l),len(group)):
                w=group[j]
                if w["src_start_s"]>=h:break
                x=max(l,w["src_start_s"]);z=min(h,w["src_end_s"])
                if z>x:result.append((x+delta,z+delta))
    return result

def pauses(intervals):
    end=None;out=[]
    for a,b in sorted(intervals):
        if end is not None and round(a-end,6)>0:out.append(round(a-end,6))
        end=b if end is None else max(end,b)
    return out

def stats(ep,kind,gaps):
    return dict(episode=ep,version=kind,count=len(gaps),total_s=round(sum(gaps),6),
            **{f"p{p}_s":round(float(np.percentile(gaps,p)),6) if gaps else None for p in (10,25,50,75,90,95,99)})
def main():
    by=[];allg=[];samples=[]
    eps=["mecra1","mecra2","mecra3"]
    words=rows(ROOT/"data/derived/dev/units_dev.jsonl")
    for ep in eps:
        gaps=pauses(projected([u for u in words if u["episode"]==ep],me_clips(ep)))
        by.append(stats(ep,"editor",gaps));allg.extend(gaps)
        samples.extend(dict(episode=ep,pause_s=g) for g in gaps)
    pool=stats("dev123","editor",allg)
    by.append(pool)
    csv_out(R/"pause_dev.csv",by)
    csv_out(R/"pause_samples.csv",samples)
    cfg=dict(method="descriptive_estimate",episodes=eps,distribution=pool,
        population="Positive gaps between the union of surviving Recut word intervals on the edited timeline, both mics together. Excludes heads and tails.",
        quantile="pooled, linear",target_s=pool["p50_s"],upper_s=pool["p90_s"],
        rule="After early cuts, shorten internal pauses strictly above upper_s to target_s. Retained voiced units are protected. Allow for the 10 ms join.")
    assert 0<cfg["target_s"]<=cfg["upper_s"]
    save(ROOT/"configs/pause.json",cfg)
    print(*by,sep="\n")
if __name__=="__main__":main()

"""OOF errors grouped by simultaneous raw-source speech. No test input."""
from collections import defaultdict
import json
from pathlib import Path

import numpy as np

from dev_data import DATA, DEV, EPS, csv_out, rows
from freeze_dev import verify
from v2_core import SEEDS, runtime


def timeline_offsets():
    # Use the unedited two-clip sequences only. Match source to track time.
    report = []
    offsets = {}
    for ep in EPS:
        seqs = defaultdict(list)
        for item in rows(DATA/"edits"/f"{ep}.jsonl"):
            if item["project"]=="main":
                seqs[item["sequence"]].append(item)
        eligible = []
        for name, items in seqs.items():
            if len(items)!=2 or min(r["src_end_s"] for r in items)<1000:
                continue
            starts = {r["source"].split(".")[0].split()[0]:round(r["timeline_start_s"]-r["src_start_s"],6)
                      for r in items}
            if set(starts)=={"Eren","Semih"}:
                eligible.append((name,starts))
        assert eligible and all(v==eligible[0][1] for _,v in eligible)
        name, offset = eligible[0]
        for speaker,seconds in offset.items():
            offsets[ep,speaker]=round(seconds*1000000)
            report.append(dict(episode=ep,speaker=speaker,source_to_timeline_s=seconds,sequence=name))
    return offsets,report


def flags(data, offsets):
    # Half-open intervals on the unedited timeline, with microsecond resolution.
    def aligned(r):
        shift = offsets[r["episode"],r["speaker"]]
        return (round(r["src_start_s"]*1e6)+shift, round(r["src_end_s"]*1e6)+shift)
    voices = defaultdict(list)
    for r in data:
        voices[r["episode"],r["speaker"]].append(aligned(r))
    for group in voices.values():
        assert all(x[1]<=y[0] for x,y in zip(group,group[1:]))
    import bisect
    times = []
    for r in data:
        a,b = aligned(r)
        other = "Semih" if r["speaker"]=="Eren" else "Eren"
        track = voices[r["episode"],other]
        i = max(0,bisect.bisect_left(track,(a,))-1)
        total = 0
        while i<len(track) and track[i][0]<b:
            s,e=track[i]
            total += max(0,min(b,e)-max(a,s))
            i+=1
        times.append(total/(b-a))
    return np.array(times)


def main():
    release = verify()
    data = rows(DEV/"units_dev.jsonl")
    assert {r["episode"] for r in data}==set(EPS)
    offsets,alignment=timeline_offsets()
    fraction = flags(data,offsets)
    idx = [i for i,r in enumerate(data) if r["label"] in (0,1)
           and not r["ambiguous"] and not r["in_content_cut"]]
    fraction = fraction[idx]
    units = [data[i] for i in idx]
    ep = np.array([r["episode"] for r in units])
    y = np.array([r["label"] for r in units])
    keys = [r["cand_id"] for r in units]
    directory = Path("results")/release["version"]/"predictions"
    probs = {}
    for system in ("audio","text","early","late","cutback","cutback+early"):
        out = []
        for seed in ([0] if system=="cutback" else SEEDS):
            pred = {r["cand_id"]:r["pred"] for r in rows(directory/f"{system}_clean_{seed}.jsonl")}
            out.append([pred.get(cid,-1) for cid in keys])
        probs[system]=np.array(out)
    summ = []
    for scope, episodes in [("dev123",EPS),("mecra12",EPS[:2]),*((e,[e]) for e in EPS)]:
        for criterion, positive in [("any",fraction>0),("half",fraction>=.5)]:
            for overlap in (False,True):
                mask = np.isin(ep,episodes)&(positive==overlap)
                label = y[mask]
                for system, preds in probs.items():
                    if "mecra3" in episodes and system.startswith("cutback"):
                        continue
                    p = preds[:,mask]
                    assert (p>=0).all() and len(label)
                    fp = ((p==1)&(label==0)).sum(1).mean()
                    fn = ((p==0)&(label==1)).sum(1).mean()
                    summ.append(dict(scope=scope,criterion=criterion,overlap=int(overlap),system=system,
                            n=len(label),cuts=int(label.sum()),cut_pct=round(100*label.mean(),3),
                            false_cut=round(fp,2),missed_cut=round(fn,2),errors=round(fp+fn,2),
                            error_pct=round(100*(fp+fn)/len(label),3)))
    folder=Path("results/error_analysis")
    folder.mkdir(parents=True,exist_ok=True)
    csv_out(folder/"alignment.csv",alignment)
    csv_out(folder/"overlap.csv",summ)
    csv_out(folder/"overlap_main.csv",[r for r in summ if r["criterion"]=="any" and
           ((r["scope"]=="dev123" and r["system"]=="early") or
           (r["scope"]=="mecra2" and r["system"] in ("cutback","cutback+early","early")))])


if __name__=="__main__":
    main()


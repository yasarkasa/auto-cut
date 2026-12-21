"""Read-only application of pre-test-freeze feature definitions to the test split."""
import time
START = time.perf_counter()
import sys
import json
from pathlib import Path
import resource
import platform
import numpy as np
from dev_data import DATA, rows, dump, csv_out
from freeze_dev import verify, digest

EP = "mecra4"
D = DATA/"test"
R = Path("results/test")
P = R/"predictions"
CFG = json.loads(Path("configs/episodes.yaml").read_text())[EP]
DUR = json.loads(Path("configs/episode_durations.json").read_text())[EP]


def timer(name,start,folder=R,seconds=DUR,extra_rss=0):
    dt=time.perf_counter()-start
    rss=max(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,extra_rss)
    r=dict(stage=name,episode=EP,speaker="both",audio_s=seconds,elapsed_s=round(dt,4),
           rtf=round(dt/seconds,7),peak_rss_bytes=rss,machine=platform.machine(),os=platform.system())
    (folder/"resources").mkdir(exist_ok=True,parents=True)
    csv_out(folder/"resources"/f"{name}.csv",[r])
    print(r,flush=True)


def blind():
    data=[r for r in rows(DATA/"units.jsonl") if r["episode"]==EP]
    assert data and all(r["split"]=="test" and r["label"] is None for r in data)
    assert len(set(r["cand_id"] for r in data))==len(data)
    return data


def extract(stage):
    import features as f
    from features_v2 import alternative
    import noise_dev as noise
    from build_units import voiced_gaps, TICKS
    assert verify()["version"]=="v1"
    data=blind()
    D.mkdir(parents=True,exist_ok=True)
    R.mkdir(parents=True,exist_ok=True)
    f.EPS=(EP,)
    f.FEAT=D
    f.OUT=R
    if stage=="prepare":
        levels=[]
        for key,group in f.recordings(data):
            pcm=DATA/"asr/work"/f"{EP}_{key[1]}.f32"
            words=[(round(r["src_start_s"]*TICKS),round(r["src_end_s"]*TICKS),r["kind"],r["text"])
                   for r in group if r["kind"]=="word"]
            _,level=voiced_gaps(pcm,words)
            levels.append(dict(episode=EP,speaker=key[1],threshold_dbfs=round(level,4)))
        csv_out(R/"energy_thresholds.csv",levels)
        (D/"cand_ids.json").write_text(json.dumps([r["cand_id"] for r in data]))
        f.linguistic(data)
    else:
        assert [r["cand_id"] for r in data]==json.loads((D/"cand_ids.json").read_text())
        if stage=="audio_pros":
            f.acoustic(data)
        elif stage=="audio_ssl":
            f.ssl(data)
        elif stage=="bert":
            f.bert([c for _,group in f.recordings(data) for c,_,_ in f.lexical(group)])
        elif stage in ("small","plain"):
            f.FEAT=D/stage
            f.FEAT.mkdir(exist_ok=True)
            ctx,flags,_=zip(*(x for key,g in f.recordings(data) for x in alternative(key,g,stage)))
            f.save("text_lex",flags,len(data))
            f.bert(ctx)
        elif stage in ("noise_ssl","noise_pros"):
            noise.FEAT,noise.OUT,noise.FOLDER=D,R,D/"noise"
            noise.FOLDER.mkdir(exist_ok=True)
            noise.csv_out=lambda path,rec:csv_out(R/path.name,rec)
            (noise.ssl if stage=="noise_ssl" else noise.acoustic)(data)
        else:
            raise ValueError(stage)
    timer(stage,START)


if __name__=="__main__":
    extract(sys.argv[1])


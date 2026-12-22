"""Per-process adapter for the exact pre-test-freeze feature definitions."""
from pathlib import Path
import sys,json
import numpy as np
from autocut.models import CACHE
from autocut.recut import ROOT,save
sys.path.insert(0,str(ROOT/"scripts"))
from build_units import voiced_gaps,TICKS
from dev_data import dump,rows

def units(work):
    pcm=work/"mono.f32"
    total=round(pcm.stat().st_size/4/16000*TICKS)
    words=[]
    for w in sorted(json.loads((work/"words.json").read_text())["words"],key=lambda u:u["start"]):
        start=max(round(w["start"]*TICKS),words[-1][1] if words else 0)
        end=min(total,round(w["end"]*TICKS))
        if end>start and w["text"].strip():words.append((start,end,"word",w["text"]))
    gaps,db=voiced_gaps(pcm,words) if words and total>=TICKS//100 else ([],None)
    units=[dict(episode="input",speaker="mix",cand_id=f"mix_{i:08d}",src_start_s=l/TICKS,src_end_s=h/TICKS,
                dur_s=(h-l)/TICKS,kind=k,text=t) for i,(l,h,k,t) in enumerate(sorted(words+gaps))]
    dump(work/"units.jsonl",units)
    save(work/"energy.json",dict(threshold=db,words=len(words),voiced_gaps=len(gaps)))
    return units

def features(stage,work):
    import features as f
    f.FEAT=work
    f.MODELS=CACHE
    signal=np.memmap(work/"mono.f32",dtype="<f4",mode="r")
    if len(signal)<1600:signal=np.pad(signal,(0,1600-len(signal)))
    f.audio=lambda key:signal
    data=rows(work/"units.jsonl")
    if stage=="prosody":
        level=json.loads((work/"energy.json").read_text())["threshold"]
        f.save("audio_pros",list(f.prosody(("input","mix"),data,level)),len(data))
    elif stage=="bert":
        context, flags, _ = zip(*f.lexical(data))
        np.save(work/"text_lex.npy", np.asarray(flags, np.float32))
        f.bert(list(context))
    elif stage=="xlsr":
        f.ssl(data)
    else:raise ValueError(stage)

if __name__=="__main__":features(sys.argv[1],Path(sys.argv[2]))

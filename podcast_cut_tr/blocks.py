"""Per-process adapter for the exact pre-test-freeze feature definitions."""
from pathlib import Path
import sys,json
import numpy as np
from podcast_cut_tr.recut import ROOT,save
sys.path.insert(0,str(ROOT/"scripts"))
from build_units import voiced_gaps,TICKS
from dev_data import dump,rows
from features import lexical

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
    if units:np.save(work/"text_lex.npy",np.array([v for _,v,_ in lexical(units)],np.float32))
    return units

def features(stage,work):
    import features as f
    f.FEAT=work
    f.MODELS=ROOT/"data/raw/models"
    signal=np.memmap(work/"mono.f32",dtype="<f4",mode="r")
    if len(signal)<1600:signal=np.pad(signal,(0,1600-len(signal)))
    f.audio=lambda key:signal
    data=rows(work/"units.jsonl")
    if stage=="prosody":
        level=json.loads((work/"energy.json").read_text())["threshold"]
        f.save("audio_pros",list(f.prosody(("input","mix"),data,level)),len(data))
    elif stage=="bert":
        f.bert([c for c,_,_ in lexical(data)])
    elif stage=="xlsr":
        f.ssl(data)
    else:raise ValueError(stage)

if __name__=="__main__":features(sys.argv[1],Path(sys.argv[2]))

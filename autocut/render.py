"""Source-clock edit decisions and streaming mono PCM rendering."""
import csv
import numpy as np
import soundfile as sf

END_SILENCE_S=.5

def plan(units,info,pause,trim_ends=False):
    sr=info["rate"]
    total=info["frames"]
    fade=round(sr*.010)
    def frame(t):return max(0,min(total,round(t*sr)))
    upper=round(sr*pause["upper_s"])
    target=round(sr*pause["target_s"])
    edits=[]
    prev=None
    pending=[]
    def add(a,b,reason,u=None):
        if b>a:
            edits.append(dict(start_frame=a,end_frame=b,start_s=a/sr,end_s=b/sr,
                word=u["text"] if u else "",score=u["score"] if u else "",
                reason=reason,cand_id=u["cand_id"] if u else "",
                votes=u["votes"] if u else ""))
    for unit in units:
        a,b=frame(unit["src_start_s"]),frame(unit["src_end_s"])
        if unit["pred"]:
            add(a,b,"early_"+unit["kind"],unit)
            pending.append((a,b))
            continue
        if prev is not None:
            # Measure retained silence on the edited clock. Never cut a retained voiced island.
            gaps=[];cursor=prev
            for lo,hi in pending:
                if lo>cursor:gaps.append((cursor,lo))
                cursor=max(cursor,hi)
            if cursor<a:gaps.append((cursor,a))
            length=sum(r-l for l,r in gaps)
            joins=sum(1 for i,(l,r) in enumerate(pending) if not i or l>pending[i-1][1])
            if length-joins*fade>upper:
                # Preserve the two ends. Count the overlap at the central splice.
                keep=target+fade
                for _ in range(len(gaps)+2):
                    left=keep//2;right=length-(keep-left)
                    offset=0;trim=[]
                    for l,r in gaps:
                        x=max(0,left-offset);z=min(r-l,right-offset)
                        if z>x:trim.append((l+x,l+z))
                        offset+=r-l
                    combined=sorted(pending+trim)
                    n=sum(1 for i,(l,r) in enumerate(combined) if not i or l>combined[i-1][1])
                    if keep==target+n*fade:break
                    keep=min(length,target+n*fade)
                for l,r in trim:add(l,r,"pause")
        prev=b;pending=[]
    if trim_ends and prev is not None:
        # Leave half a second outside the first and last retained units.
        edge=round(sr*END_SILENCE_S)
        first=next(frame(u["src_start_s"]) for u in units if not u["pred"])
        for a,b in ((0,first-edge),(prev+edge,total)):
            for r in sorted(edits,key=lambda r:r["start_frame"]):
                if r["end_frame"]<=a or r["start_frame"]>=b:continue
                add(a,r["start_frame"],"end_silence")
                a=r["end_frame"]
            add(a,b,"end_silence")
    edits.sort(key=lambda r:r["start_frame"])
    kept=[];cursor=0
    for r in edits:
        if r["start_frame"]<cursor:raise ValueError("Overlapping decisions")
        if cursor<r["start_frame"]:kept.append((cursor,r["start_frame"]))
        cursor=r["end_frame"]
    if cursor<total:kept.append((cursor,total))
    return edits,kept

def render(source,dest,kept,rate):
    fade=round(.010*rate)
    end=0;tail=np.zeros(0,np.float32);timeline=[]
    expected=sum(r-l for l,r in kept)
    fmt="RF64" if expected*3+1024>=2**32 else "WAV"
    with sf.SoundFile(source) as src,sf.SoundFile(dest,"w",samplerate=rate,channels=1,format=fmt,subtype="PCM_24") as out:
        for i,(a,b) in enumerate(kept):
            src.seek(a)
            n=b-a
            join=min(len(tail),n//2)
            if join:
                head=src.read(join,always_2d=True,dtype="float32").mean(1)
                w=np.linspace(0,1,join,dtype="float32") if join>1 else np.array([.5],np.float32)
                out.write(tail[:-join])
                out.write(tail[-join:]*(1-w)+head*w)
            elif len(tail):out.write(tail)
            start=end-join
            end=start+n
            timeline.append(dict(src_start_s=a/rate,src_end_s=b/rate,timeline_start_s=start/rate,
                                 timeline_end_s=end/rate,crossfade_frames=join))
            hold=min(fade,n//2) if i+1<len(kept) else 0
            left=n-join-hold
            while left:
                size=min(left,rate*15)
                block=src.read(size,dtype="float32",always_2d=True)
                if len(block)!=size:raise EOFError(source)
                out.write(block.mean(1));left-=size
            tail=src.read(hold,always_2d=True,dtype="float32").mean(1) if hold else np.zeros(0,np.float32)
        if out.tell()!=end:raise ValueError("Output sample count")
    return timeline,end

def cuts_csv(path,edits):
    columns=["start_frame","end_frame","start_s","end_s","word","score","reason","cand_id","votes"]
    with path.open("w",newline="",encoding="utf-8") as f:
        w=csv.DictWriter(f,columns)
        w.writeheader()
        w.writerows(edits)

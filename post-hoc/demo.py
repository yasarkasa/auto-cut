"""Render post-hoc excerpts from Premiere source -> timeline mappings. No fitted models."""
import time
started=time.perf_counter()
from inspect_demo import *
import resource,csv,hashlib
import soundfile as sf
out=Path("post-hoc/demo")
res=Path("post-hoc/results")
for path in [out,res]: path.mkdir(exist_ok=True,parents=True)
def save(name,rs):
    with (res/name).open("w") as f:
        w=csv.DictWriter(f,rs[0].keys())
        w.writeheader()
        w.writerows(rs)
rate=16000
fade=round(.008*rate)
def tick(t): return round(t*rate)
raw={sp:np.memmap("data/derived/asr/work/mecra4_"+sp+".f32",mode="r",dtype="<f4") for sp in speakers}
def parts(clips,start,end,apply=False):
    pieces=[]
    for sp in speakers:
        cuts=[(tick(a[i]),tick(b[i])) for i in np.flatnonzero((s==sp)&(cb==0)&(p==1)&(a<end)&(b>start))] if apply else []
        track=[]
        for t,u,x,z,w in clips:
            if w!=sp or z<=start or x>=end:continue
            d=tick(t)-tick(x)
            x,z=tick(max(x,start)),tick(min(z,end))
            spans=[]
            for i,j in cuts:
                if j<=x or i>=z: continue
                if i>x:spans.append((x,i))
                x=max(x,j)
            if x<z:spans.append((x,z))
            for l,r in spans:
                if track and track[-1][1]==l+d and track[-1][2]==d:
                    track[-1]=(track[-1][0],r+d,d,sp)
                else:track.append((l+d,r+d,d,sp))
        pieces.extend(track)
    return sorted(pieces)
def mix(pieces,point):
    # Group connected timeline intervals. Preserve simultaneous speakers.
    groups=[]
    for l,r,d,sp in pieces:
        if not groups or l>=groups[-1][1]:
            groups.append([l,r,[]])
        groups[-1][1]=max(r,groups[-1][1])
        groups[-1][2].append((l,r,d,sp))
    wave=np.zeros(sum(v-u for u,v,g in groups),np.float32)
    pos=prev=0
    markers=[]
    for u,v,g in groups:
        clip=np.zeros(v-u,np.float32)
        join=min(fade,prev//2,len(clip)//2)
        pos-=join
        for l,r,d,sp in g:
            q=raw[sp][l-d:r-d].copy()
            assert len(q)==r-l
            f=min(len(q)//2,fade)
            if f:
                ramp=np.linspace(0,1,f)
                if l>u:q[:f]*=ramp
                if r<v:q[-f:]*=ramp[::-1]
            clip[l-u:r-u]+=q
            if l<=point+d<r:markers.append(pos+point+d-u)
        if join:
            ramp=np.linspace(0,1,join)
            wave[pos:pos+join]*=1-ramp
            clip[:join]*=ramp
        wave[pos:pos+len(clip)]+=clip
        prev=len(clip)
        pos+=prev
    assert markers and max(markers)-min(markers)<tick(.06),markers
    wave=wave[:pos]
    ramp=np.linspace(0,1,tick(.075))
    wave[:len(ramp)]*=ramp
    wave[-len(ramp):]*=ramp[::-1]
    return wave,min(markers)/rate

def duration(c,start):
    end=total=0
    for l,r,_,_ in parts(c,start,start+180):
        total+=max(0,r-max(end,l))
        end=max(end,r)
    return total/rate
def metrics(start):
    m=(y>=0)&(a>=start)&(a<start+180)
    extra=m&(cb==0)&(p==1)
    return dict(n=int(m.sum()),error_rate=float((p[m]!=y[m]).mean()),correct_extra=int((y[extra]==1).sum()),
        false_extra=int((y[extra]==0).sum()),cb_errors=int((cb[m]!=y[m]).sum()),practical_errors=int((p[m]!=y[m]).sum()))
target=float((p[y>=0]!=y[y>=0]).mean())
def choose():
    candidates=[]
    for start in range(90,int(min(cfg["raw_seconds"].values()))-180,5):
        if 3950<=start+180 and start<=4170: continue
        if not ((a>=start)&(a<start+180)&(y>=0)).any():continue
        m=metrics(start)
        if m["correct_extra"]<=m["false_extra"]:continue
        if min(duration(c,start) for c in (rough,final))<=126:continue
        candidates.append((abs(m["error_rate"]-target),start))
    return min(candidates)[1]
typ=choose()
note=[]; files=[]
for label,start,focus in [("tipik",typ,7103),("es_zamanli",3970,6666)]:
    assert start<a[focus]<start+180 and cb[focus]==0 and p[focus]==1 and y[focus]==int(label=="tipik")
    # Use the middle of the overlapped word as a common listening marker.
    point=tick((a[focus]+b[focus])/2)
    note.append(dict(passage=label,source_start=start,source_end=start+180,seed=0,target_error_rate=target,
        **metrics(start),cand_id=units[focus]["cand_id"],speaker=s[focus],word=units[focus]["text"],
        start_s=a[focus],end_s=b[focus],other_words=" ".join(units[j]["text"] for j in others(focus)),
        cutback=cb[focus],practical=p[focus],editor=y[focus]))
    versions=[("cutback",rough,False),("cutback_early",rough,True),("eren",final,False)]
    data=[]
    for name,c,apply in versions:
        pieces=parts(c,start,start+180,apply)
        sample,mark=mix(pieces,point)
        present=any(l<=point+d<r and sp==s[focus] for l,r,d,sp in pieces)
        assert present==(name=="cutback" or (name=="eren" and y[focus]==0))
        data.append((name,sample,mark))
    gain=.94/max(float(np.max(np.abs(x))) for _,x,_ in data)
    for name,sample,mark in data:
        path=out/f"{label}_{name}.wav"
        sf.write(path,sample*gain,rate,subtype="PCM_16")
        check,sr=sf.read(path)
        assert sr==rate and np.isfinite(check).all() and .001<np.std(check) and np.max(abs(check))<.95
        assert 120<=len(check)/rate<=180
        files.append(dict(passage=label,version=name,path=str(path),seconds=round(len(check)/rate,3),
             mark_s=round(mark,3),peak=round(float(np.max(abs(check))),6),rms=round(float(np.std(check)),6),
             gain=gain,fade_ms=fade*1000/rate,sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
save("demo_selection.csv",note);save("demo_files.csv",files)
save("demo_time.csv",[dict(stage="demo",elapsed_s=time.perf_counter()-started,peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,audio_s=sum(r["source_end"]-r["source_start"] for r in note))])
print(*note,sep="\n")
print(*[(r["path"],r["seconds"],r["mark_s"]) for r in files],sep="\n")

"""Two post-hoc listening examples cut directly from the complete mono test artifacts."""
from deploy_score import R,ROOT,JOBS,read,me_clips,rows,csv_out,sha,json,sf,np
from pathlib import Path
import html
EP="mecra4"
D=R/"demo"
W=R/"private"/EP

def span(clips,start,end):
    parts=[]
    for c in clips:
        l=c["src_start_s"]
        r=min(c["src_end_s"],l+c["timeline_end_s"]-c["timeline_start_s"])
        if l<end and r>start:
            offset=c["timeline_start_s"]-l
            parts.append((max(start,l)+offset,min(end,r)+offset))
    if not parts:return 0,0
    return min(l for l,r in parts),max(r for l,r in parts)

def mark(clips,t):
    def project(c):
        q=np.clip(t,c["src_start_s"],c["src_end_s"])
        return (abs(t-q),float(q+c["timeline_start_s"]-c["src_start_s"]))
    return min(project(c) for c in clips)[1]

def write_audio(file,path,a,b):
    with sf.SoundFile(file) as f:
        sr=f.samplerate
        f.seek(round(a*sr))
        x=f.read(round(b*sr)-round(a*sr),always_2d=True,dtype="float32").mean(1)
    assert len(x)==round(b*sr)-round(a*sr) and np.std(x)>.0001
    sf.write(path,x,sr,subtype="PCM_24")
    return len(x)/sr,sha(path)

def main():
    D.mkdir(exist_ok=True)
    labels=rows(W/"candidates.jsonl")
    decisions=rows(W/"decisions.jsonl")
    sources=me_clips(EP)
    editor=sum(sources.values(),[])
    timeline=json.loads((W/"timeline.json").read_text())
    published=next(x for x in read(ROOT/"results/data/final_sequence_check.csv") if x["episode"]==EP)
    lag=float(published["lag_s"])
    cfg=json.loads((ROOT/"configs/episodes.yaml").read_text())[EP]
    final=ROOT/"data/raw"/cfg["folder"]/cfg["published"]
    a=np.array([u["src_start_s"] for u in labels])
    b=np.array([u["src_end_s"] for u in labels])
    valid=np.array([u["label"] is not None for u in labels])
    pred=np.array([u["pred"] for u in decisions])
    err=valid & np.array([u["label"]!=p for u,p in zip(labels,pred)])
    # Corpus used only to verify simultaneous speech for this demo, never for predictions.
    original=[u for u in rows(ROOT/"data/derived/test/units_all.jsonl") if u["kind"]=="word"]
    others={s:[u for u in original if u["speaker"]==s] for s in sources}
    def simultaneous(i):
        def active(sp):
            return [u for u in others[sp] if a[i]<u["src_end_s"] and b[i]>u["src_start_s"]]
        pairs=[]
        for e in active("Eren"):
            for h in active("Semih"):
                left=max(a[i],e["src_start_s"],h["src_start_s"])
                right=min(b[i],e["src_end_s"],h["src_end_s"])
                if right-left<.15:continue
                # Verify the actual simultaneous fragment in the final Premiere tracks,
                # even if a longer transcript unit straddles the edit.
                for ce in sources["Eren"]:
                    if ce["src_end_s"]<=left or ce["src_start_s"]>=right:continue
                    for ch in sources["Semih"]:
                        x=max(left,ce["src_start_s"],ch["src_start_s"])
                        z=min(right,ce["src_end_s"],ch["src_end_s"])
                        if z-x<.15:continue
                        if abs(ce["timeline_start_s"]-ce["src_start_s"]-ch["timeline_start_s"]+ch["src_start_s"])<.01:
                            pairs.append((z-x,(x+z)/2,e["text"],h["text"]))
        return max(pairs,default=(0,0,"",""))
    candidates=[]
    for i in np.flatnonzero(err & (pred==1)):
        if labels[i]["kind"]!="word":continue
        overlap,middle,ew,sw=simultaneous(i)
        if not overlap:continue
        db=labels[i]["mic_dbfs"]
        if min(db.values())< -42:continue
        start=round(middle)-30
        x,z=span(editor,start,start+60)
        if 32<z-x<60.1:
            candidates.append((overlap,int(i),start,middle,ew,sw))
    overlap,i,fail,mid,ew,sw=max(candidates)
    target=err.sum()/valid.sum()
    normal=[]
    for t in range(0,int(a.max())-60,1):
        if abs(t-fail)<65:continue
        mask=(a>=t)&(a<t+60)&valid
        if mask.sum()<100 or not pred[mask].any():continue
        e=err[mask].mean()
        normal.append((abs(e-target),t))
    for _,typical in sorted(normal):
        x,z=span(editor,typical,typical+60)
        if 35<=z-x<=60.01:break
    records=[];details=[]
    for name,start in [("tipik",typical),("es_zamanli",fail)]:
        end=start+60
        mask=(a>=start)&(a<end)&valid
        l,h=span(editor,start,end)
        pl,ph=span(timeline,start,end)
        assert 0<h-l<=60.1 and 0<ph-pl<=60.1
        clips=[("ham",JOBS[EP],start,end,mid),("eren",final,l+lag,h+lag,mark(editor,mid)+lag),
               ("urun",R/EP/"kurgu.wav",pl,ph,mark(timeline,mid))]
        for version,file,x,y,point in clips:
            path=D/f"{name}_{version}.wav"
            seconds,digest=write_audio(file,path,x,y)
            position=point-x if name=="es_zamanli" else None
            if position is not None:assert 0<position<seconds
            records.append(dict(example=name,version=version,file=path.name,seconds=round(seconds,6),
                       source_start=start,source_end=end,from_s=x,to_s=y,mark_s=round(position,3) if position else "",sha256=digest))
        details.append(dict(example=name,n=int(mask.sum()),errors=int(err[mask].sum()),error_rate=err[mask].mean(),
                            episode_rate=target,source_start=start,source_end=end))
    item=labels[i]
    incident=dict(cand_id=item["cand_id"],mixture=item["text"],speaker=item["speaker"],
            start=a[i],end=b[i],overlap_s=round(overlap,4),eren=ew,semih=sw,editor=item["label"],
            prediction=decisions[i]["pred"],votes=decisions[i]["votes"],**item["mic_dbfs"])
    csv_out(R/"demo.csv",records)
    csv_out(R/"demo_windows.csv",details)
    csv_out(R/"demo_error.csv",[incident])
    print(details,incident,sep="\n")
    for r in records:print(r["file"],r["seconds"],r["mark_s"])
    player(records,details,incident)

def player(records,details,incident):
    head="""<!doctype html><html lang="tr"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>MECRA 4 · Tek kanal</title>
<style>
body{max-width:840px;margin:5vh auto;padding:0 5vw;background:#f8f6f0;color:#162e2a;font:16px/1.55 system-ui}
small{color:#576965;font-weight:650;letter-spacing:.05em}h1{font-size:clamp(30px,5vw,54px);letter-spacing:-.045em;margin:8px 0}h2{letter-spacing:-.025em}
section{margin:35px 0;border-top:2px solid #163c34}article{padding:12px 0;display:grid;grid-template-columns:150px 1fr 170px;align-items:center;gap:12px;border-top:1px solid #c2c9c4}
audio{width:100%;height:42px}button{border:0;border-radius:7px;color:white;background:#205d4f;padding:12px;cursor:pointer;font-weight:600}button:hover{background:#123b34}
@media(max-width:620px){article{grid-template-columns:1fr 1fr}audio{grid-column:1/-1;grid-row:2}}
</style><small>MECRA 4 &nbsp; / &nbsp; TEK KANAL</small><h1>Bir dakika, üç sürüm</h1>
<p>Her karşılaştırma aynı 60 saniyelik ham kaydı izler. Eren’in yayımlanmış kurgusu ve ürün çıktısı kendi zaman çizelgelerinden alınmıştır.</p>"""
    for d in details:
        normal=d["example"]=="tipik"
        title="Tipik pasaj" if normal else "Eşzamanlı konuşma · Yanlış kesim"
        desc=(f'Puanlanan {d["n"]} birimin {d["errors"]} tanesinde hata var. Birim başına hata oranı bölüm ortalamasına yakın.' if normal else
              f'Eren “{html.escape(incident["eren"])}”, Semih “{html.escape(incident["semih"])}” derken ürün aynı aralığı kesiyor. Düğmeler ilgili anın dört saniye öncesinden başlatır.')
        head+=f'<section><h2>{title}</h2><p>{desc}</p>'
        for r in records:
            if r["example"]!=d["example"]:continue
            name={"ham":"Ham kayıt","eren":"Eren’in kurgusu","urun":"Ürün · early"}[r["version"]]
            btn=(f'<small>{r["seconds"]:.1f} sn</small>' if normal else f'<button data-t="{r["mark_s"]}">▶ {r["mark_s"]:.1f}. saniye</button>')
            head+=f'<article><b>{name}</b><audio controls preload="metadata" src="{r["file"]}"></audio>{btn}</article>'
        head+="</section>"
    (D/"index.html").write_text(head+"""<script>
const players=document.querySelectorAll('audio');
players.forEach(a=>a.onplay=()=>players.forEach(b=>{if(b!==a)b.pause()}));
document.querySelectorAll('button').forEach(b=>b.onclick=()=>{const a=b.parentNode.querySelector('audio');a.currentTime=Math.max(0,Number(b.dataset.t)-4);a.play()})
</script></html>""")
if __name__=="__main__":main()

import csv,hashlib,json
from pathlib import Path
D=Path("post-hoc/demo")
O=Path("post-hoc/results")
with (O/"demo_files.csv").open() as f: files=list(csv.DictReader(f))
with (O/"demo_selection.csv").open() as f: notes=list(csv.DictReader(f))
def stamp(sec):
    mins,sec=divmod(float(sec),60)
    return f"{int(mins):02d}:{sec:04.1f}".replace(".",",")
versions={"cutback":"Cutback¹","cutback_early":"Cutback + early","eren":"Eren’in son kurgusu"}
html="""<!DOCTYPE html><html lang="tr"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>MECRA 4 · Kurgu karşılaştırması</title>
<style>
body{background:#faf8f3;color:#182e2b;font:16px/1.55 system-ui;margin:0 auto;max-width:910px;padding:4vw}
h1,h2{line-height:1.15;letter-spacing:-.03em}h1{font-size:clamp(32px,5vw,54px);margin:12px 0}
header,small{color:#596761}header{font-size:13px;letter-spacing:.14em;font-weight:650}
section{border-top:2px solid #244e45;padding-top:8px;margin:35px 0}
article{display:grid;grid-template-columns:1fr 2fr 155px;gap:14px;align-items:center;padding:12px 0;border-top:1px solid #c9d0c8}
audio{width:100%;height:42px}button{border:0;padding:12px;background:#18594c;color:white;border-radius:8px;font-weight:600;cursor:pointer}
button:hover{background:#0e3e33}button:focus-visible{outline:3px solid #d46c2d}
@media(max-width:650px){article{grid-template-columns:1fr 1fr}audio{grid-row:2;grid-column:1/-1}}
</style>
<header>MECRA 4 · TEST SONRASI DİNLEME</header>
<h1>Kurgu karşılaştırması</h1>
<p>Düğmeler işaretli sözcüğün dört saniye öncesinden başlatır. Kesimler değiştiği için aynı sözcüğün zamanı sürüme göre farklıdır.</p>"""
for item in notes:
    label=item["passage"]
    if label=="tipik":
        heading="Tipik pasaj · Doğru ek kesim"
        desc=f'Eren’in “{item["word"]}” sözcüğünü Cutback koruyor. Model ve editör kesiyor. Pasajda düzeltme sayısı {item["cb_errors"]} iken ek kesimlerle {item["practical_errors"]} oluyor.'
    else:
        heading="Eşzamanlı konuşma · Yanlış kesim"
        desc=f'Semih “{item["other_words"]}” derken Eren “{item["word"].strip(".")}” diyor. Model bu yanıtı kesiyor. Cutback ve editör koruyor. Hata bu sözcükte.'
    html+=f'<section><h2>{heading}</h2><small>Ham kayıt {stamp(item["source_start"])} – {stamp(item["source_end"])}</small><p>{desc}</p>'
    for r in files:
        if r["passage"]!=label:continue
        path=Path(r["path"])
        assert path.parent==D and hashlib.sha256(path.read_bytes()).hexdigest()==r["sha256"]
        html+=f'<article><strong>{versions[r["version"]]}</strong><audio preload="metadata" controls src="{path.name}"></audio><button data-time="{r["mark_s"]}">▶ {stamp(r["mark_s"])} anı</button></article>'
    html+="</section>"
html+="""<small>¹ Cutback için eldeki en eski otomatik kayıt kullanıldı. Önceden elle düzenlenmiş olabilir. Modelde 0 numaralı tohum kullanıldı. Sürümler aynı iki mikrofon kaydından 8 ms çapraz geçişle üretildi. Müzik ve yayın işlemesi hariçtir.</small>
<script>
const players=document.querySelectorAll('audio');
players.forEach(a=>a.addEventListener('play',()=>players.forEach(b=>{if(b!==a)b.pause()})));
document.querySelectorAll('button').forEach(b=>b.onclick=()=>{
const a=b.parentNode.querySelector('audio');a.currentTime=Math.max(0,Number(b.dataset.time)-4);a.play()
})
</script></html>"""
assert html.count("<audio ")==6
(D/"index.html").write_text(html)


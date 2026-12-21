import csv,json,hashlib,subprocess
from pathlib import Path
O=Path("post-hoc/results")
R=Path("results/test")
def read(path):
    with path.open() as f:return list(csv.DictReader(f))
def number(n):return f"{float(n):.2f}".replace(".",",")
plan=json.loads((R/"opened.json").read_text())
assert subprocess.check_output(["git","rev-parse","pre-test-freeze"],text=True).strip()==plan["tag"]
subprocess.run(["git","diff","--exit-code","pre-test-freeze","--",".",":(exclude).gitignore"],check=True)
for path,sha in {**plan["code"],"configs/frozen.json":plan["base"],str(R/"auxiliary.json"):plan["auxiliary"],
                 **json.loads((R/"auxiliary.json").read_text())["hashes"],**json.loads((R/"predictions.sha256.json").read_text())}.items():
    assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==sha
logs=[]
for cond in plan["conditions"]:
    log=(R/f"logs/leakage_{cond}.log").read_text().splitlines()[1]
    assert log.startswith("leakage checks passed")
    logs.append(cond+"  "+log)
    for pop in ("all","residual"):
        meta=json.loads((R/f"eval/{pop}/{cond}/scores_test.meta.json").read_text())
        assert meta["episodes"]==["mecra4"] and meta["boot"]==plan["boot"] and meta["window_s"]==180
(O/"leakage.txt").write_text("\n".join(logs)+"\n")
rows=read(O/"conditions.csv")
lookup={(r["system"],r["condition"],r["split"]):r for r in rows}
n=read(R/"counts.csv")[0]
lines=["# MECRA 4 · İki mikrofonlu test ve dinleme notları",f'**Ana sonuç · early tek başına**  ·  Tüm birimlerde {number(lookup["early","clean","all"]["cpm"])} düzeltme / 10 dk. Bu sonuç iki ayrı mikrofon üzerinden, beş tohumun ortalamasıyla hesaplandı.',
'Cutback yalnızca rakiptir. `cutback+early` ikincil bir karşılaştırmadır. Ürün tek kanallı sesi doğrudan işler. [Tek kanallı kullanım koşulu ve yeni demolar](../results/deploy/README.md)',
f'Git etiketi `pre-test-freeze` · `{plan["tag"]}`',
'Test öncesi dondurulan v1 paketinde early, audio ve text vardı. Ek sistemlerin ayarları test etiketleri açılmadan MECRA 1–3 ile tamamlandı. Late için bölüm dışı tahminler kullanıldı. Ablasyonların C değerleri ve eşikler geliştirme katlarının ortancalarıdır. Dondurma ve test betiklerinin hash kayıtları results/test/opened.json dosyasındadır.',
f'{n["units"]} birimden {n["ambiguous"]} belirsiz birim ve uzun kesimlerdeki {n["in_content_cut"]} birim dışarıda kaldı. Tüm kümede {n["scored"]}, Cutback’in bıraktığı kümede {n["residual"]} birim var. Payda iki kümede de aynı ham bölüm süresidir.',
'**Cutback başlangıcının güvenilirliği düşük.** En eski otomatik kayıt kullanıldı. Önceden elle düzenlenmiş olması, başlangıcın hata sayısını olduğundan düşük gösterebilir. Kalan birimlerin seçimi de bu kayda bağlıdır.',
'## Düzeltme / 10 dk',
'Her sistem için beş tohumun ortalaması, sabit kurallar için tek sonuç gösterilir. Köşeli parantezler ortak kaynak pencerelerinden hesaplanan %95 güven aralıklarıdır. 180 saniyelik pencereler 2.000 kez örneklendi. Aralıklar bu bölümdeki değişimi ölçer.',
'| Sistem | Tümü | Kalan |\n|---|---:|---:|']
def cell(r):return f'{number(r["cpm"])} [{number(r["low"])} – {number(r["high"])}]'
systems=["early","audio","text","late","early_no_ssl","early_no_bert","text_lex_only","cutback","rule_dur","rule_filler","cutback+early"]
for k in systems:lines[-1]+=f'\n| {k} | {cell(lookup[k,"clean","all"])} | {cell(lookup[k,"clean","residual"])} |'
lines+=["## F · Tümü / kalan","Metin yoksa early ve late doğrudan ses modelinin kararını kullanır. Metin gerektiren bağımsız sistemler için puan verilmez. Her birimdeki metin, bölüm ve birim türü korunarak 100 kez karıştırıldı. Komut satırı puanlayıcısında ilk karıştırma yer alır. Buradaki ortalama, saklanan 100 karıştırmanın tamamını içerir. Her sistemin ilk karıştırması ve diğer koşulların her tohumu için hata sayıları ve güven aralıkları puanlayıcıyla doğrulandı.",
"| Sistem | "+" | ".join(plan["conditions"])+" |\n|---|"+"---:|"*len(plan["conditions"])]
for k in systems:
    cells=[" / ".join(number(lookup[k,c,p]["cpm"]) for p in ("all","residual")) if (k,c,"all") in lookup else "—" for c in plan["conditions"]]
    lines[-1]+="\n| "+k+" | "+" | ".join(cells)+" |"
lines+=["## G · Kaynak ölçümü","results/resources.csv çalışma sürelerini, gerçek zaman katsayılarını ve süreç başına tepe RSS değerlerini içerir. Eşzamanlı işler nedeniyle satırlar toplanarak geçen süre bulunamaz. Makine kaydı results/machine.json içindedir. Tarihsel A, B, B2 ve ses çözme kayıtlarında RAM ölçümü yoktu. Ayrı ölçümler post-hoc_preparation_profile satırlarındadır. B2 bellek profili yalnız geliştirme bölümlerini kapsar. Eski B betiğinin durdurma koşulu çalıştı ve ürettiği tablo öncekiyle birebir doğrulandı.",
"## H · İkincil karşılaştırmanın eski demoları","demo/index.html iki pasajın altı kaydını karşılaştırır. Önceden seçilen 0 numaralı tohum kullanıldı. Tipik örnek, ek kesimlerin net yarar sağladığı yeterli uzunluktaki pencerelerde bölümün birim başına hata oranına yakınlığına göre seçildi. İkinci örnek belirli bir yanlış kesimi gösterir. Pasajların tamamı için ölçüler results/demo_selection.csv içindedir.",
"İki mikrofonun Premiere klipleri aynı ham aralıklardan yeniden oluşturuldu. Modelin ek kesimleri ilgili mikrofon kanalına uygulandı. Diğer kanalın sesi korunur. Boşta kalan zaman kapatılır. Üç sürümde pasaj başına ortak kazanç ve 8 ms geçiş kullanılır. Müzik ve yayın miksajı dahil değildir."]
Path("post-hoc/README.md").write_text("\n\n".join(lines)+"\n")
print(plan["tag"],len(rows),"aggregate rows",len(read(O/"shuffled.csv")),"shuffle rows")
print(*logs,sep="\n")


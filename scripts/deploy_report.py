"""Write deployment tables and the Turkish report from the measured artifacts."""
from deploy_score import *
from podcast_cut_tr.telemetry import enrich
import hashlib
from podcast_cut_tr.infer import frozen

def num(x,d=2):return f"{float(x):.{d}f}".replace(".",",")
def clock(x):
    s=round(float(x))
    return f"{s//3600:02d}:{s//60%60:02d}:{s%60:02d}"
def table(head,body):
    return "\n".join(["| "+" | ".join(head)+" |","|---|"+"---:|"*(len(head)-1)]+["| "+" | ".join(map(str,r))+" |" for r in body])
def sec(ms):return num(1000*float(ms),0)
def name(ep):return {"mecra4":"MECRA 4","poser0":"POSER 0","poser2bonus":"POSER 2+1 bonus","dev123":"MECRA 1–3"}[ep]
def generate():
    spec=frozen()
    old=read(ROOT/"post-hoc/results/test.csv")
    now=read(R/"summary.csv")
    checks=read(R/"final_sequence_check.csv")
    pause=read(R/"pauses.csv")
    opts=json.loads((ROOT/"configs/pause.json").read_text())
    dev=read(R/"pause_dev.csv")
    def prior(s):return next(x for x in old if x["system"]==s and x["split"]=="all")
    out=["# Tek karışık kanaldan otomatik kurgu",
        "**Ana sistem tek başına early.** Recut Türkçe dökümünden çıkarılan sözcükler ve sesli boşluklar için dondurulmuş beş v1 modeli kullanıldı. Her model kendi eşiğiyle karar verdi. Üründe en az üç kesme oyu kesim sayıldı. Yeni eğitim veya eşik seçimi yapılmadı.",
        "## İlk MECRA 4 testi · İki ayrı mikrofon",
        table(["Rol","Sistem","Düzeltme / 10 dk","%95 GA"],[(role,s,num(prior(s)["cpm"]),num(prior(s)["low"])+" – "+num(prior(s)["high"])) for role,s in [("Ana","early"),("Rakip","cutback"),("İkincil","cutback+early")]]),
        "Bu tabloda öğrenilmiş sistemlerin beş tohum ortalaması gösteriliyor. Cutback başlangıcı en eski otomatik kayıt olduğu için güvenilirliği düşük. Önceden düzenlenmiş olabilir. Cutback sadece rakip olarak raporlandı. Ürünün çalışma hattında kullanılmıyor. [Ayrıntılı ilk rapor](../../post-hoc/README.md)",
        "## Kullanım koşulu · Tek kanal",
        "MECRA 4 daha önce açılmış bir bölümde yeni kullanım koşuludur. Karışık kayıtta birimler yeniden çıkarıldığı ve oylama kullanıldığı için ilk testle doğrudan fark hesabı yapılmamalıdır. POSER kayıtları tek cihazdan geliyor. Ürün stereo girdileri eşit ağırlıklı tek kanala indiriyor.",
        table(["Kayıt","Birim","Belirsiz","İçerik","Puanlanan","Kesik","Yanlış kesim","Kaçan","Düzeltme / 10 dk","%95 GA","Kesim F1"],
        [[name(r["episode"]),r["units"],r["ambiguous"],r["content"],r["n"],r["true_cut"],r["fp"],r["fn"],num(r["cpm"]),num(r["low"])+" – "+num(r["high"]),num(r["f1"],3)] for r in now]),
        "Her birim baskın mikrofondaki kaynak aralığına göre etiketlendi. MECRA 4’te baskınlık ölçüsü, aynı zaman aralığında iki orijinal mikrofondan hangisinin ortalama kare enerjisinin yüksek olduğudur. Mikrofon kazancı, sızıntı ve eşzamanlı konuşma bu kestirimi etkileyebilir. POSER’da tek kaynak kullanıldı.",
        "En az yarısı çıkarılan birimler kesik, tamamı tutulanlar korunmuş sayıldı. Kısmi belirsizlikler ve en az 10 saniyelik içerik kesiminin tamamen içinde kalanlar puan dışı. Payda ham kayıt süresidir. Puanlar bağımsız evaluation/score.py komutundan alındı. Her kayıt için 180 saniyelik pencerelerle 2.000 bootstrap örneklemesi yapıldı. Bu aralıklar kayıt içi değişkenliği gösterir. Model oy payı puanlayıcıya verilen skordur. Puanlayıcıdaki seed 0 tek birleşik karar dosyasının kimliğidir.",
        "Düzeltme ölçütü birim kararlarını değerlendirir. Duraklamalar ve çıkışın toplam süresi aşağıda ayrıca ölçülmüştür.",
        "## Süre ve kaynaklar",
        table(["Kayıt","Ham","Eren","Ürün","Ürün / Eren","Çalışma (sn)","RTF","Tepe RSS (MiB)"],
          [[name(r["episode"]),clock(r["raw_s"]),clock(r["editor_s"]),clock(r["product_s"]),num(r["ratio"],3),num(r["elapsed_s"]),num(r["rtf"],4),num(r["peak_rss_MiB"],1)] for r in now]),
        "Eren süresi doğrulanmış Premiere dizisinin tamamıdır. Ürün uzun içerik kararları veya yayın müziği ekleme gibi işlemler yapmıyor. Süre oranı bunları da yansıtır. Önceden başlatılmış Recut adımı hash doğrulamasıyla kullanıldı ve süresi dahil edildi. Eşzamanlı çalışan işlerin etkisi ölçümlere dahildir. Tepe RSS süreçler arasındaki en yüksek tek süreç değeridir. macOS süreç bellek ayak izi farklı bir ölçümdür ve calisma.json içinde ayrıca belirtilmiştir. GPU çalışmaları nedeniyle bu değer RSS’den yüksek olabilir.",
        "## Duraklama kestirimi",
        f'MECRA 1–3 son kurgularında, tutulan sözcük parçaları zaman çizelgesine taşındı. İki izdeki örtüşmeler birleştirildi. Baş ve son hariç pozitif aralıkların tümü birlikte sayıldı. {opts["distribution"]["count"]} aralıktan ortanca {sec(opts["target_s"])} ms ve 90. yüzdelik {sec(opts["upper_s"])} ms olarak kestirildi. Üst sınırı aşan iç duraklamalar hedefe kısaltılır. Korunan sesli bölgeler bölünmez. Bu betimsel bir kestirimdir.',
        table(["Kayıt","Sürüm","Adet","Ortanca (ms)","P90 (ms)","P95 (ms)","Toplam (sn)"],
           [[name(r["episode"]),{"raw":"Ham","editor":"Eren","product":"Ürün"}[r["version"]],r["count"],sec(r["p50_s"]),sec(r["p90_s"]),sec(r["p95_s"]),num(r["total_s"])] for r in [dev[-1],*pause]]),
        "Karşılaştırma aynı ham dökümdeki sözcük aralıklarının her sürümün gerçek zaman çizelgesine taşınmasıyla yapıldı. Bu aralıklarda sözcüksüz sesler bulunabilir. Korumaya alınmış sesli bölgeler nedeniyle ölçülen sözcük arası aralıklar kuraldaki sınırı aşabilir.",
        "## POSER son dizi denetimi",
        table(["Bölüm","Dizi","Proje (sn)","Yayın (sn)","Kayma (sn)","RMS korelasyonu","Dakika ortancası"],
         [[name(r["episode"]),r["sequence"],num(r["timeline_s"],3),num(r["published_s"],3),num(r["lag_s"]),num(r["rms_corr"],4),num(r["median_window_corr"],4)] for r in checks]),
        "Her dizinin ZOOM kliplerinden kurulan ses zarfı yayımlanmış MP3’ün çözülen örnekleriyle karşılaştırıldı. Yayın süresine %1 içinde kalan en yüksek korelasyonlu dizi kullanıldı. RoughCut proje içindeki dizi adıdır. [Tüm dizi adayları](sequence_audit.csv)",
        "## Dinleme",
        "[İki pasajı aç](demo/index.html). Ham aralıkların her biri 60 saniyedir. Editör örneği yayından, ürün örneği çalışmanın tam WAV dosyasından kesildi. Tipik pasajın birim başına hata oranı bölüm ortalamasına yakındır. İkinci pasaj editörün koruduğu eşzamanlı konuşma aralığında ürünün yaptığı bir kesimi gösterir.",
        "## Çıktılar",
        table(["Kayıt","Ses","Kesimler","Çalışma","Puanlar"],[[name(ep),f"[WAV]({ep}/kurgu.wav)",f"[CSV]({ep}/kesimler.csv)",f"[JSON]({ep}/calisma.json)",f"[CSV](eval/{ep}/scores_test.csv)"] for ep in JOBS]),
        "[Kullanım](../../docs/URUN.md) · [Ölçümler](summary.csv) · [Duraklamalar](pauses.csv) · [Denetim](validation.json)"]
    checks={}
    for ep in JOBS:
        folder=R/ep
        metric=json.loads((folder/"calisma.json").read_text())
        if "early_numpy" not in metric["versions"]:
            enrich(R/"private"/ep,metric)
            save(folder/"calisma.json",metric)
        print(ep,metric["versions"]["early_numpy"],"Max worker footprint MiB",metric["max_worker_macos_footprint_bytes"]/2**20)
        assert metric["thresholds"]==spec["models"]["early"]["threshold"]
        assert metric["seeds"]==spec["seeds"]
        assert metric["frozen_sha256"]==sha(ROOT/"configs/frozen.json")
        assert metric["pause_sha256"]==sha(ROOT/"configs/pause.json")
        assert metric["asr"]["source_sha256"]==sha(JOBS[ep])
        assert "leakage checks passed" in (R/f"eval/{ep}/check.log").read_text()
        meta=json.loads((R/f"eval/{ep}/scores_test.meta.json").read_text())
        assert meta["episodes"]==[ep] and meta["boot"]==2000
        checks[ep]=dict(leakage="passed",boot=meta["boot"],files={file.name:sha(file) for file in folder.glob("*") if file.is_file()})
    for r in read(R/"demo.csv"):
        assert sha(R/"demo"/r["file"])==r["sha256"]
    save(R/"validation.json",dict(frozen=sha(ROOT/"configs/frozen.json"),pause=sha(ROOT/"configs/pause.json"),checks=checks))
    (R/"README.md").write_text("\n\n".join(out)+"\n")
    print(*[t for t in out if t.startswith("|")][:5],sep="\n")
if __name__=="__main__":generate()

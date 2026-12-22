# Codex görevi 7: İngilizce arayüz ve "Auto-Cut" adı

Depo: `podcast-cut-tr/` (`main` = `1629c1c`). Kurallar aynı: modeller, eşikler, `evaluation/` ve kayıtlı sonuç dosyaları değişmez. Yeni eğitim yok.

Eren'in isteği: ders İngilizce, uygulamanın arayüzü de İngilizce olsun. Adında "podcast" geçmesin, adı **Auto-Cut** olsun.

## 1. Ad değişikliği
- Uygulamanın görünen adı **Auto-Cut**. Python paketinin adı `autocut` olsun (`podcast_cut_tr/` → `autocut/`), komutlar `python -m autocut edit …` ve `python -m autocut app`. Başlatıcı `Auto-Cut.command`.
- Paketi kullanan tüm betikleri, testleri, README'yi ve `scripts/setup_app.sh` dosyasını güncelle. Eski adla kayıtlı sonuç dosyalarının içeriğine dokunma. Gerekirse README'de "earlier runs were recorded under the package name `podcast_cut_tr`" diye not düş.
- GitHub deposunun adını `auto-cut` yap: `gh repo rename auto-cut` komutunu kullan ve yerel `origin` adresini güncelle. GitHub eski adresi yönlendirir.

## 2. İngilizce arayüz ve çıktılar
- Web arayüzündeki, komut satırındaki ve uyarılardaki tüm metinler İngilizce olsun. Yoğunluk seçenekleri: **Conservative / Normal / Aggressive**. CLI seçeneği `--density conservative|normal|aggressive`.
- Gürültü uyarısı: "This recording looks noisy. Fewer cuts may be made."
- Yeni çıktı adları: `edited.wav`, `cuts.csv`, `run.json`. Kanal başına çıktılar: `edited_<track>.wav`.
- Kod içindeki Türkçe hata mesajlarını da İngilizceye çevir. Gömülü Recut Türkçe motorunun iç kodu ve "Recut Türkçe" adı olduğu gibi kalsın. Türkçe konuşmayı yazıya döken araç o.
- `docs/app.png` ekran görüntüsünü İngilizce arayüzle yeniden al.

## 3. Gürültü eşiği kontrolü
Eşik 18,21 dB. Temiz POSER kayıtları ise 19,30 ve 19,55 dB, yani eşiğe çok yakın. Tek cihazla yapılmış temiz bir kayıtta uyarının yanlışlıkla çıkma riski var. `examples/tipik_ham.wav` ve MECRA 4 tek kanal girdisinin değerlerini de `noise_estimate.csv` dosyasına ekle. Eşiği değiştirme, yalnızca bu riski README'de bir cümleyle belirt.

## 4. Kapanış
- Ürün testleri (15), puanlayıcı testleri (9), `check_public.py` ve temiz klon doğrulaması (83 satır) yeniden geçmeli.
- Tek commit: `rename to Auto-Cut, English interface (post-test)`.
- Ardından yalnızca `main` dalını push et (`git push origin main`).

## 4b. Konuşma koruması ve `--audit` hatası (demo kaydından önce yap)
Claude, bağımsız kayıtlarda iki sorun buldu ve MECRA 1–3 üzerinde bir kural seçti. Ölçüm: `post-hoc/speech_protection.py` ve `post-hoc/results/speech_protection.csv`. Modeller, eşikler ve `configs/frozen.json` değişmez.
1. `analysis.py` dosyasında `import json` eksik, bu yüzden `--audit` çöküyor. Ekle ve `--audit` ile çalışan bir test yaz.
2. Pakete `protect.py` ekle: `post-hoc/speech_protection.py` içindeki `protect()` ile aynı kural.
   - Yazıya dökülmemiş sesli bölge 1,04 saniyeden uzunsa hiç kesilmez (eğitimdeki en uzun bölge).
   - Kesilen bir kelimenin en az yarısı sessizse (`share = 0.5`) yalnızca sessiz kısımları kesilir. Kenar payı 30 ms, en kısa korunan ses 50 ms, köprülenen boşluk 30 ms.
   - Ses eşiği olarak kanalın `energy.json` içindeki `threshold` değerini kullan.
   - Kural karardan sonra, `plan()` çağrısından önce uygulanır. Çok mikrofonda her kanala ayrı, ortak karardan (`consensus`) önce uygula. Bu yol birim sınırlarının eşit olduğunu varsayıyorsa uygulama, yalnızca tek kanalda bırak ve bana yaz.
   - `decisions.jsonl` modelin özgün kararını korumaya devam eder. `run.json` içine kuralın adı, değerleri ve korunan saniye yazılır.
   - Varsayılan açık olsun. CLI'da `--no-protect` eski davranışı aynen versin.
3. Kontrol: MECRA 4, POSER 0 ve POSER 2+1 için korunan çıktı süreleri CSV'deki `output_vs_editor` değerleriyle uyumlu olmalı. `--no-protect` ile örnek çıktının eskisiyle birebir aynı olduğunu doğrula. Eski `results/deploy/` dosyalarının üzerine yazma.
4. Bağımsız kayıtları yeni sürümle yeniden çalıştır (yaklaşık 10 dakika, kayıtlar inmiş durumda). Önce `../auto-cut-external/run/` altındaki `source.*`, `excerpt.wav` ve `excerpt.json` dosyalarını aynı klasör yapısıyla `../auto-cut-external/run-protected/` altına kopyala, sonra: `.venv/bin/python -B post-hoc/external_check.py ../auto-cut-external/run-protected`. Çıkan iki CSV'yi `post-hoc/results/external_summary_protected.csv` ve `external_types_protected.csv` olarak kaydet. Sonuç kötüleşirse de değiştirmeden raporla.
5. Ses ve dökümler (`auto-cut-external/`) Git'e girmez.

## 5. Demo kaydı (sunumda canlı demo aksarsa yedek)
Yönerge, canlı demo çalışmazsa diye bir kayıt istiyor.
- `ffmpeg` ile iki kısa MP4 üret (1920×1080). Her birinde dalga formu ya da spektrogram görüntüsü, üstte İngilizce başlık ve zaman çizelgesinde kesim yerlerinin işaretleri olsun.
  1. `demo_typical.mp4`: `examples/tipik_ham.wav` (raw) → Auto-Cut çıktısı → editörün kurgusu, arka arkaya. Bölüm başlıkları "Raw", "Auto-Cut", "Editor" olsun.
  2. `demo_failure.mp4`: `results/deploy/demo/es_zamanli_*` dosyalarıyla aynı yapı. Hata anında (56:44.4, pasaj içinde 30,4 s) bir işaret ve "Overlapping speech: backchannel cut removes 250 ms of the other speaker" yazısı olsun.
- Ayrıca uygulamanın ekran kaydı (`demo_app.mov`): arayüz açılsın, örnek dosya sürüklensin, Normal seçilsin, Edit'e basılsın, sonuç oynatılsın. macOS ekran kaydı izni gerekiyorsa dur ve Eren'e söyle, Eren kaydı kendisi alabilir.
- Dosyaları depo klasörünün yanındaki `auto-cut-demo/` klasörüne koy. Bu klasör deponun dışında kalır ve Git'e girmez. Hata pasajı özeldir.

## 6. Teslim etiketi ve herkese açma (en son)
Bunu yalnızca Claude son raporu (`docs/report/REPORT-DRAFT.md` ve `docs/report/Kahraman_YZM5110_Practical.pdf`, v1.0) depoya koyduktan sonra yap. O zamana kadar bekle. Eren "rapor hazır" dediğinde başla.
1. `docs/report/` altındaki rapor dosyalarını, `build_pdf.py` ve `style.css` dosyalarını commit et: `final report v1.0`. `docs/report/make_figures.py`, `docs/report/figures/`, `post-hoc/duration_baseline.py`, `post-hoc/speech_protection.py`, `post-hoc/external_check.py` ve `post-hoc/results/` altındaki `duration_baseline.csv`, `speech_protection.csv`, `external_*.csv` dosyaları da girsin (Claude ekledi; commit'ten önce `make_figures.py`, `duration_baseline.py` ve `speech_protection.py` betiklerini çalıştırıp hatasız bittiklerini ve CSV'lerin değişmediğini doğrula). `docs/CODEX-GOREV-*.md` dosyaları da girsin. Bunlar Türkçe çalışma notları. `AI_USAGE.md` da girsin: görev 4–7 için kendi satırlarını (tarih, araç, katkı, doğrulama) İngilizce ekle.
2. `scripts/check_public.py` ve temiz klon doğrulamasını son kez çalıştır. Dikkat: `has_local_path`, PDF'in sıkıştırılmış baytlarında rastgele `~/` eşleşmesi bulup hata veriyor (yanlış alarm). PNG'deki gibi PDF için de ayrı bir yol ekle: sıkıştırılmış akışları açıp metni ve üst veriyi tara, ham sıkıştırılmış baytları tarama. Denetimi PDF için tamamen kapatma.
3. `git tag -a submission -m "YZM5110 practical project submission"` komutunu çalıştır, ardından `git push origin main` ve `git push origin submission`.
4. Depoyu herkese açık yap: `gh repo edit --visibility public --accept-visibility-change-consequences`.
5. Giriş yapmamış bir tarayıcı gibi `curl -sI https://github.com/<kullanıcı>/auto-cut` komutuyla sayfanın 200 döndüğünü doğrula.

## Bitince bana (Eren'e) şunu ver
(1–5 bitince bir kez, 6 bitince bir kez.)
- Yeni depo adresi.
- Demo dosyalarının yolları.
- 6'dan sonra: `submission` etiketinin commit kimliği ve deponun herkese açık olduğunun kanıtı.
- Yeni ekran görüntüsünün yolu.
- Test ve doğrulama sonuçları.
- Commit kimliği.

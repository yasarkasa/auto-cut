# Codex görev 8: son paket ve yayın

Eren "rapor hazır" dedi. Rapor v1.0 `docs/report/Kahraman_YZM5110_Practical.pdf` içinde. Bu görev, görev 7 §6'nın yerine geçer. Dondurulmuş modellere, eşiklere, `evaluation/` klasörüne ve kayıtlı sonuç dosyalarına dokunma. Rapor metnini ve PDF'i değiştirme. Bir hata görürsen dur ve Eren'e yaz.

## 1. Eksikler
1. **`AI_USAGE.md`:** görev 4–7 için kendi satırlarını İngilizce ekle: tarih, araç adı (OpenAI Codex), yapılan iş, doğrulama. Şunları açıkça yaz: gömülü transkripsiyon ve web arayüzü, `autocut` adı ve İngilizce arayüz, konuşma koruması (`protect.py`; kuralı Claude tasarladı, sen uyguladın), bağımsız kayıtların yeniden çalıştırılması, demo kayıtları. Claude'un satırlarını değiştirme.
2. **`scripts/check_public.py`:** PDF'lerde ham sıkıştırılmış baytları tarama, çünkü yanlış alarm veriyor. PDF'in metnini çıkarıp aynı yasaklı kalıpları orada ara. Metin çıkarma aracı yoksa betik bunu açıkça söylesin ve başarısız olsun, sessizce geçmesin. Yeni bir çalışma zamanı bağımlılığı ekleme.
3. **`README.md`:** Claude raporun bağlantısını ve post-hoc betiklerin komutlarını ekledi. Sen yalnızca şu notu ekle: "`examples/tipik_urun.wav` and `results/deploy/` were recorded before the speech protection rule. Use `--no-protect` to reproduce them." Bu cümlenin doğru olduğunu örnek kayıtla kontrol et.
4. **`post-hoc/external_check.py`:** Claude `--no-protect` seçeneğini ekledi ve gereksiz `json` satırını kaldırdı, ama gerçek kayıtlarla çalıştırmadı. Bahane kaydını iki ayarla da geçici bir klasörde çalıştır. Çıktı süresi korumasız 385.33 s, korumalı 575.59 s olmalı. `auto-cut-external/` içindeki kayıtlı klasörlerin üstüne yazma.

## 2. Commit öncesi kontrol
- 17 ürün testi, 9 puanlayıcı testi ve `check_public.py` geçmeli.
- Commit'e girecekler: `AI_USAGE.md`, `README.md`, `scripts/check_public.py`, `docs/CODEX-GOREV-5.md` … `docs/CODEX-GOREV-8.md`, `docs/report/` (kaynak, PDF, `build_pdf.py`, `make_figures.py`, `style.css`, `figures/`) ve `post-hoc/` altındaki üç yeni betik ile altı yeni CSV.
- Commit'e girmeyecekler: ham ses, tam döküm, `auto-cut-external/`, `auto-cut-demo/`, ders PDF'leri, kimlik bilgileri. `git status` çıktısında listede olmayan bir dosya varsa ekleme, Eren'e yaz.

## 3. Yayın
1. `final report v1.0` commit'ini at.
2. Temiz klonda testleri ve `scripts/reproduce.py test` komutunu çalıştır; 83 satır aynen üretilmeli.
3. Bu commit'e `submission` tag'ini koy. `main`, `pre-test-freeze` ve `submission` dışında hiçbir şeyi push etme. `backup/pre-clean` dalını asla push etme.
4. `git ls-remote` çıktısında yalnızca bu dal ve tag'lerin olduğunu doğrula, sonra depoyu public yap.
5. Girişsiz `curl` ile depo sayfasının ve PDF'in 200 döndürdüğünü doğrula.

## 4. Rapor
Eren'e şunları yaz: commit ve tag SHA'sı, public URL, test sonuçları, §1.4'teki iki süre ve yapamadığın her şey.

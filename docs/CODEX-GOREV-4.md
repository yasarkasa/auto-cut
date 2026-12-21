# Codex görevi 4: yayın öncesi temizlik ve main dalı

Depo: `./` (son commit `db6dbc2`, dal `codex/mecra-ab`).
Kurallar aynı: model, eşik veya sonuç değişmez. Push yok, tag yok, depo herkese açılmaz. `evaluation/` dosyalarına dokunma.

1. **Rapor.** `docs/report/REPORT-DRAFT.md` dosyası Claude tarafından v0.3'e güncellendi (senin incelemendeki düzeltmeler işlendi). Olduğu gibi commit'e al. İçeriğini değiştirme. İncelemende düzeltilmemiş kalan bir madde görürsen yalnızca listele.
2. **Gizlilik temizliği (Git'e giren dosyalarda):**
   - `results/deploy/*/kesimler.csv`: Git'teki sürümden sözcük ve metin sütunlarını çıkar. Zaman, süre, puan ve karar sütunları kalsın. Tam sürüm yerelde kalabilir ama `.gitignore`'a girsin (örneğin `kesimler_full.csv` adıyla).
   - İzlenen tüm metin dosyalarında (`.log`, `.json`, `.csv`, `.md`, `.txt`) mutlak yerel yolları (kullanıcı, oturum ve belge klasörleri) göreli yola veya `<local>` yer tutucusuna çevir. Hash'i başka bir yerde kayıtlı dosyaları (ör. `configs/frozen.json`, `results/test/opened.json`, tahmin dosyaları) **değiştirme**. Bunlarda yol varsa yalnız listele.
   - Konuşmacı adları (Eren, Semih) kalabilir: iki konuşmacı da yayımlanmış podcastin sunucusu ve izin verdi.
   - `scripts/check_public.py`'ye mutlak yol ve `kesimler.csv` metin sütunu kontrolü ekle, sonra çalıştır.
3. **Yeniden doğrulama.** Temizlikten sonra yeni bir temiz klonda `python3 -B evaluation/test_scoring.py` ve `python3 -B scripts/reproduce.py test|dev|mecra4|poser0|poser2bonus` çalıştır. Sonuçlar öncekiyle aynı çıkmalı. Kaydı `reproduction/clean-clone.log`'a ekle.
4. **Lisans.** Kod için `LICENSE` (MIT, sahibi Eren Kahraman, 2026) ekle. README'de: ses örnekleri ve türetilmiş veri bu lisansın dışında; yalnız bu proje için izinli.
5. **Commit ve main.** Tek commit: `release cleanup`. Sonra yerel `main` dalını oluştur ve `codex/mecra-ab` dalını ona fast-forward ile al. `pre-test-freeze` etiketi aynı commit'i (`dbd2af5`) göstermeye devam etmeli. Push etme.

## Bitince bana (Eren'e) şunu ver
- Değişen dosya sayısı ve `check_public.py` çıktısı.
- Temiz klon sonucu (aynı mı).
- Hash'li dosyalarda kalan yol listesi (varsa).
- `git log --oneline -5 main` çıktısı.
- GitHub'da boş bir private depo açarsam push için çalıştıracağın komutlar (çalıştırma, yalnız yaz).

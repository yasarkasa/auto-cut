# Codex görevi 3: rapora bağımsız inceleme + yayın hazırlığı

Depo: `./` (son commit `1aab00c`).
Rapor taslağı: `docs/report/REPORT-DRAFT.md` (v0.2, Claude yazdı ve sayıları dosyalara karşı kontrol etti).
Teslim: 23 Aralık. Bu görev bugün bitmeli.

Kurallar (değişmedi):
- Test bölümü (MECRA 4) için yeni model, eşik veya sistem seçme. Test üzerinde yapılan her yeni hesap `post-hoc` diye etiketlenir ve sonucu ana iddiaları değiştirmez, yalnız raporlanır.
- `evaluation/` ve `docs/report/` altındaki dosyaları değiştirme. Bulduğun hataları inceleme belgesine yaz, Claude düzeltir.
- Depoyu herkese açık yapma, push etme, tag oluşturma. Bunlar Eren'in kararı.
- Ham ses, Premiere projesi ve tam döküm metni Git'e girmez.
- Depo belgeleri İngilizce olur.

## A. Bağımsız inceleme → `docs/CODEX-REVIEW.md` (İngilizce)

Raporu bir hakem gibi oku. Amaç onu onaylamak değil, zayıf yerini bulmak. Her bulgu için: önem (blocker / major / minor), raporun bölümü, kanıt (dosya ve satır veya komut çıktısı), önerilen düzeltme.

1. **Sayılar.** Rapordaki her sayıyı `[[...]]` ile gösterilen dosyadan kendin yeniden hesapla. Yuvarlama dahil uyuşmayanları listele.
2. **Füzyon kazancı gerçek mi?** Rapor, `early`'nin `audio`'ya üstünlüğünün (−3,7) çoğunlukla daha az yanlış kesimden geldiğini ve AUC'nin neredeyse aynı olduğunu söylüyor (0,882 / 0,878). Şunu post-hoc olarak ölç ve yaz: her iki sistemi de aynı sayıda kesim yapacak eşikte (her tohum için `early`'nin kesim sayısına eşitle) karşılaştır. Fark kalıyor mu? Ayrıca dev (LORO) katlarında seçilen eşiklerin `early` ve `audio` için ne kadar farklı olduğunu `results/dev/fold_choices.csv`'den raporla. Bu soru raporun ana multimodal iddiası, en önemli madde budur.
3. **Kolay birimler.** 1 saniyeden uzun birimlerin %97,5'i kesiliyor. Bunlar nedir (tür, metin, süre dağılımı)? Etiket üretiminde bir yan etki mi (ör. içerik kesimi eşiğinin hemen altındaki parçalar)? Bunlar çıkarıldığında `early`, `audio` ve hiç kesmeme değerleri ne oluyor (post-hoc)?
4. **Sızıntı.** MECRA 4'ten herhangi bir bilginin eşik, C, PCA, duraklama kuralı (`configs/pause.json`) veya demo seçimine girip girmediğini kod üzerinden izle. `configs/frozen.json` hash'i dondurma commit'iyle eşleşiyor mu?
5. **Güven aralıkları.** Küme bootstrap'ın (180 s pencere, 2000 tekrar) sistemler arasında gerçekten eşli yapıldığını kodda doğrula. 60 s ve 300 s pencereyle −3,7 farkının aralığı nasıl değişiyor (post-hoc, duyarlılık)?
6. **Ürün testi.** MECRA 4 tek kanal ve POSER sonuçlarında etiket hizalamasının (POSER korelasyonu 0,80–0,84) skoru nasıl etkileyebileceğini tartış. Demo pasajları nasıl seçildi, seçim çıktıya bakılarak mı yapıldı?
7. **Raporun söylemediği zayıflıklar.** Hocanın yönergesindeki zorunlu başlıklardan (basit referans, tek kip, ablation, eksik/bozuk/çelişen girdi, kaynak ölçümü, hata analizi, typical + failure demo) eksik veya zayıf kalanı yaz.

Sonunda en çok 10 maddelik bir öncelik listesi ver.

## B. Yayın hazırlığı

1. **README.md** (İngilizce): proje özeti (3 paragraf), ana sonuç tablosu (rapordaki §6.2 ile aynı sayılar), kurulum, her aşamanın tam komutu (Premiere çıkarma → birimler → özellikler → dev → dondurma → test → ürün), ses olmadan yeniden puanlama komutları, `python -m podcast_cut_tr edit` kullanımı, veri erişimi ve izin notu, lisans ve üçüncü taraf notu. Komutları gerçekten çalıştırarak doğrula, çalışmayanı yazma.
2. **Ses olmadan yeniden üretim.** `data/public/` altına test ve dev birim tablolarını **`text` alanı olmadan** koy (cand_id, episode, speaker, zamanlar, süre, kind, label, ambiguous, in_content_cut, split). `results/frozen/*.joblib` dosyalarının boyutunu yaz; 50 MB altındaysa Git'e girebilmeleri için `.gitignore` istisnası ekle. Sonra depoyu geçici bir klasöre `git clone` ile kopyala ve yalnız Git'teki dosyalarla `evaluation/test_scoring.py` ve test puanlamasını çalıştır; §6.2 sayılarının aynen çıktığını göster.
3. **Örnek.** `examples/` altına `results/deploy/demo/tipik_{ham,eren,urun}.wav` dosyalarını koy (her biri ≤60 s, konuşmacı izni var) ve `.gitignore`'a yalnız bu üç dosya için istisna ekle. Bir de `examples/README.md` yaz.
4. **Gizlilik.** `evaluation/results/test/listen_list.csv` ve `top_words.csv` döküm metni içeriyor: `.gitignore`'a ekle. `git ls-files` çıktısında `.wav` (examples hariç), `.prproj`, döküm metni içeren `.jsonl` veya kimlik bilgisi kalmadığını kontrol et ve çıktıyı incelemeye ekle.
5. **AI_USAGE.md** dosyasını İngilizceye çevir ve tarihli tablo yap: tarih, araç (OpenAI Codex / Claude), ne yaptı, kim kontrol etti. Claude satırları: 17 Ara inceleme (`docs/CLAUDE-REVIEW.md`); 19 Ara veri envanteri; 21 Ara görev belgeleri 1–3, bağımsız puanlayıcı ve sızıntı testleri (`evaluation/`), test sonuçlarının bağımsız yeniden puanlanması, hata analizi betiği, rapor taslağı. Türkçe görev belgeleri (`docs/CODEX-GOREV-*.md`, `docs/URUN.md` vb.) olduğu gibi kalır; README'de "working notes in Turkish" diye belirt.
6. Hepsini tek commit yap: `review + public reproduction package`. Push etme.

## Bitince bana (Eren'e) şunu ver

- `docs/CODEX-REVIEW.md` içindeki öncelik listesi,
- 2. maddenin (eşit kesim sayısında karşılaştırma) sonucu, sayılarıyla,
- temiz klondan yeniden puanlamanın sonucu,
- `git ls-files | wc -l` ve Git'e giren toplam boyut,
- commit kimliği.

# Codex görev 2 · Görev tanımı v2: editörün Cutback'ten sonra yaptığı kesimler (21–22 Aralık)

**Hazırlayan:** Claude · **Karar sahibi:** Eren · Görev 1'in A ve B çıktıları geçerli kalır. Bu belge görev 1'in B, C, D, E ve F adımlarının yerini alır.

## 0. Neden değişti?

A ve B adımlarının sonucu, Claude'un bağımsız kontrolüyle de tutarlı:

- Editör Cutback'in kesimlerini neredeyse hiç geri almıyor. Geri alınan kesim sayısı MECRA 1'de 4, MECRA 2'de 4, MECRA 3'te 0. Bu yüzden ilk görev tanımıyla model eğitmek mümkün değil.
- Buna karşılık editör, Cutback'in bıraktığı seste **çok sayıda ek kısa kesim** yapıyor. Claude'un sayımı (her konuşmacı için ayrı, 10 s'den kısa, bir Cutback kesimine bitişik olmayan): MECRA 1'de yaklaşık 135 + 122, MECRA 2'de yaklaşık 193 + 268, MECRA 3'te yaklaşık 30 + 38. Bunlara ek olarak her bölümde Cutback kesimlerinin sınırlarını genişleten yaklaşık 100–300 kesim var.
- **Gerçek editör işi, Cutback'in bıraktığı dolgu, tekrar ve yarım cümleleri kesmek.** Yeni görev bunu öğrenir.
- Etiketler yalnızca doğrulanmış son kurgudan gelir (korelasyon 0,999 ve üstü). Bu yüzden Cutback başlangıç dizilerindeki belirsizlik etiketleri etkilemez. Cutback yalnızca bir rakip sistem olarak puanlanır. Güvenilir Cutback dizisi yalnız MECRA 2'de var, bunu raporda belirt.

## 1. Görev v2

- **Birim:** Recut Türkçe dökümündeki her sözcük, artı dökümde sözcük olmayan ama sesli olan her bölge (VAD veya enerji ile; ≥ 0,15 s). Örneğin yazılmamış "eee"ler bu ikinci türdür.
- **Etiket:** Birimin süresinin en az %50'si son kurguda kesildiyse `label = 1`. Tamamen tutulduysa `label = 0`. Arada kalanlar `ambiguous`.
- **Dışarıda bırakılanlar:** Son kurguda 10 s veya daha uzun kesimlerin içindeki birimler (`in_content_cut`). Bunlar içerik kararlarıdır.
- **Bölme:** MECRA 1 ve 2 geliştirme, MECRA 3 ek geliştirme. MECRA 3'ün başlangıç dizisi belirsiz olsa da etiketleri son kurgudan geldiği için kullanılabilir. MECRA 4 test seti, etiketleri model ve eşik dondurulana kadar açılmaz.
- **Kullanıcı ölçütü:** Kalan editör düzeltmesi / 10 dk = yanlış kesilen birimler + kaçırılan kesimler. Claude'un puanlayıcısı bunu hesaplıyor.

## 2. Adımlar

### C. Döküm (hemen başla, en uzun adım)
- Recut Türkçe motoru (`mlx-whisper large-v3-turbo`, sözcük zamanlı) ile her konuşmacının ham wav dosyasını işle. MECRA 1–4, 8 dosya.
- Ek olarak Recut Türkçe eklemeleri kapalı düz bir Whisper dökümü üret (`*.plain.words.json`) ve küçük modelle (`small`) bir döküm üret.
- Süreleri ve gerçek zaman katsayısını `results/resources.csv` dosyasına yaz.

### B2. Birim ve etiket (`scripts/build_units.py`)
- Çıktı: `data/derived/units.jsonl`. Alanlar: `cand_id, episode, speaker, src_start_s, src_end_s, dur_s, label, ambiguous, in_content_cut, split, kind ∈ {word, voiced_gap}, text` (`voiced_gap` için `text` boş).
- `results/data/unit_stats.csv`: bölüm başına birim sayısı, kesilme oranı, tür bazında kesilme oranı ve en sık kesilen 30 sözcük. MECRA 4 için yalnızca birim sayısını yaz.
- Cutback rakip dosyası: `results/predictions/cutback_clean_0.jsonl`. Birim Cutback'in kaldırdığı aralıklarda kalıyorsa `pred = 1`, `score = pred`, `threshold = 0.5`. Her bölüm için başlangıç dizisinin güvenilirliğini `configs/episodes.yaml` dosyasındaki kanıta göre raporla.

### D. Özellikler
Görev 1'in D adımı aynen geçerli. Değişiklikler:
- **Ses:** Birim penceresi ve iki yanından 0,5 s.
- **Metin:** Birimin sözcüğü ve ±10 sözcük bağlam. Sözcüksel özellikler: dolgu listesi ("eee, ııı, şey, yani, işte, hani, aslında, falan, böyle"), önceki 5 sözcükte aynı sözcük var mı, önceki 30 s içinde sıralı n-gram tekrarı, birim `voiced_gap` mi.
- **Kural:** Metin bloğunda zaman, süre ve duraklama alanı olmaz. Sütun adlarını `data/derived/features/columns.json` dosyasına yaz.

### E. Modeller
- Görev 1'in E adımındaki sistemler aynı kalır. `cutback` artık bir tahmin dosyası olarak var.
- Ek sistemler:
  - `rule_filler`: dolgu listesindeki sözcükler ve `voiced_gap` birimler kesilir. Bitişik tekrarın ilk kopyası da kesilir.
  - `cutback+early`: Cutback'in kestikleri ile modelin kestiklerinin birleşimi. Pratikte kullanılacak sistem budur.
- Eşik geliştirme setinde ayarlanır (MECRA 1–3 için bölüm bazında birini dışarıda bırakan çapraz doğrulama), sonra dondurulur. 5 tohum.

### F. Dayanıklılık
Görev 1'deki koşullar (`text_missing`, `text_small_asr`, `text_plain_whisper`, `text_shuffled`, `audio_noise_10db`).
- `text_small_asr` ve `text_plain_whisper` koşullarında birimler farklı döküme göre değişir. Bu yüzden etiketli birimler sabit tutulur. Metin bloğu, birimin zamanıyla örtüşen sözcüklerden yeniden hesaplanır.

### G ve H
Görev 1'deki gibi. Demo, son kurgu ile Cutback'in ve `cutback+early` sisteminin karşılaştırmasıdır.

## 3. Haber noktaları
1. C adımını başlat. Beklerken B2'yi yaz.
2. `unit_stats.csv` dosyasını Eren'e göster.
3. D ve E adımlarını yalnız geliştirme setinde çalıştır, sonra `check_leakage.py` ve `score.py --split dev` çalıştır.
4. Test seti, Claude'un sızıntı incelemesinden sonra Eren'in onayıyla tek seferde açılır.

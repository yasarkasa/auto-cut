# Codex görev 1 · Veri, aday, özellik, model (21–22 Aralık)

**Hazırlayan:** Claude, Eren'in onayıyla · **Teslim:** 23 Aralık · **Karar sahibi:** Eren

Bu belge tek başına anlaşılır. Bağlam için şu iki dosyaya bakılabilir: `CLAUDE-REVIEW.md` ve `VERI-ENVANTERI.md`.

## 0. Araştırma sorusu (daraltılmış)

Cutback (Premiere eklentisi) Eren'in Türkçe podcast kayıtlarında otomatik kısa kesimler öneriyor. Eren bu kesimlerin bir kısmını sonradan geri alıyor. **Görev:** Cutback'in önerdiği her kısa kesim için editörün onu kabul edip etmeyeceğini tahmin etmek. Ses ve döküm temsillerini birleştiren öğrenilen bir model, tek kipli modelleri ve Cutback'in kendisini geçebilir mi?

- Kullanıcı ölçütü: 10 dakika başına editör düzeltmesi. Bu, yanlış kabul edilen kesimlerle yanlış reddedilen kesimlerin toplamıdır.
- Kapsam dışı: 10 saniyeden uzun kesimler. Bunlar içerik kararıdır.

## 1. Çalışma düzeni

- Yeni ve ayrı bir klasör kullan: `~/Documents/GitHub/podcast-cut-tr/` (git, ileride public olacak).
- Teslim edilmiş ilk ödev klasörüne **dokunma.**
- Ham ses, `.prproj` ve kaynak klasörü (`~/Documents/Sinekedi/`) **yalnız okunur.** Önce kopyala, kopya üzerinde çalış.
- Büyük ses dosyaları, gömmeler ve kişisel veriler git'e girmez (`.gitignore`). `data/derived/` altındaki küçük jsonl/csv dosyaları git'e girebilir.
- Her script `results/` altına çıktı yazar. Elle sayı yazma.
- Claude yalnız okuyarak bu klasörü inceleyecek. Claude'un kodu `evaluation/` altına gelecek. Bu klasöre yazma, oradaki dosyaları içe aktarma.

## 2. Adımlar

### A. Premiere'den kesim aralıkları (`scripts/extract_premiere.py`)
- `.prproj` dosyası gzip ile sıkıştırılmış bir XML'dir. Zaman birimi tick: 1 s = 254016000000.
- Zincir: `Sequence → AudioClipTrack → ClipItems → AudioClipTrackItem (Start/End) → SubClip → AudioClip/Clip (InPoint/OutPoint, Source)`.
- Her dizi ve ses izi için şu alanları çıkar: kaynak dosya, kaynak giriş ve çıkış saniyesi, zaman çizelgesindeki başlangıç ve bitiş.
- Çıktı: `data/derived/edits/<bölüm>.jsonl`.
- **Son dizinin doğrulanması:** Son diziyi kaynak aralıklarından yeniden kur (iki konuşmacı izini zaman çizelgesi konumlarına göre karıştır, 16 kHz mono). Yayımlanan mp3/wav ile zarf korelasyonunu ve süre farkını ölç, `results/data/final_sequence_check.csv` dosyasına yaz.
- Her bölüm için hangi dizinin "Cutback RoughCut", hangisinin "son kurgu" olduğunu bu doğrulamaya dayanarak `configs/episodes.yaml` dosyasına yaz.
- Bölümler: MECRA 1 (Resident Evil), MECRA 2 (Digger), MECRA 3 (Primetime), MECRA 4 (You Can See Everything). POSER yalnız zaman kalırsa.

### B. Aday ve etiket (`scripts/build_candidates.py`)
- Her konuşmacı kaynağı için şu aralıkları hesapla: Cutback'in kaldırdığı aralıklar (R_cb) ve son kurguda kaldırılan aralıklar (R_fin).
- **Aday:** R_cb içinde, süresi 0,15–10 s olan her aralık.
- **Etiket:** Adayın en az %50'si R_fin içindeyse `accept = 1` (editör kesimi korudu). Aday tamamen tutulduysa `accept = 0` (editör geri aldı). Arada kalan durumları `ambiguous` olarak işaretle ve dışarıda bırak.
- **Ek sınıf (raporlama için):** Son kurguda kesilmiş, Cutback'te tutulmuş ve 10 s'den kısa aralıklar (editörün eklediği kesimler). Sayısını ve süre dağılımını ver. Bu bir model hedefi değil.
- Adayın üzerinde başlayan ve bittiği yerde süren 10 s'den uzun bir içerik kesimi varsa adayı `in_content_cut` olarak işaretle ve dışarıda bırak.
- **Bölme:** MECRA 1–3 geliştirme setidir (bölüm bazında birini dışarıda bırakan çapraz doğrulama). MECRA 4 test setidir. **MECRA 4 etiketleri model seçimi ve eşik ayarı tamamlanmadan açılmaz.**
- Çıktı: `data/derived/candidates.jsonl`. Alanlar: `cand_id, episode, speaker, src_start_s, src_end_s, dur_s, label, ambiguous, in_content_cut, split`.
- `results/data/candidate_stats.csv` dosyasına bölüm başına aday sayısı, kabul oranı ve süre histogramı yaz. **Önce bunu çalıştır ve sayıları Eren'e göster.** Bölüm başına geri alınan aday sayısı 30'un altındaysa dur ve haber ver.

### C. Döküm
- Recut Türkçe'nin motorunu kullan (`mlx-whisper`, `large-v3-turbo`, sözcük zaman damgalı). Her konuşmacının wav dosyası ayrı ayrı işlensin.
- Bu motoru önceki çalışma olarak `THIRD_PARTY.md` / `AI_USAGE.md` dosyalarına kaydet.
- Çıktı: `data/derived/asr/<bölüm>_<konuşmacı>.words.json`. Ölçülen süreyi ve gerçek zaman katsayısını kaydet.
- Dayanıklılık için ek olarak daha küçük bir model (`small`) ile ikinci bir döküm üret.
- Recut Türkçe'nin katkısını ölçmek için aynı `large-v3-turbo` modelini Recut Türkçe'nin eklemeleri olmadan da çalıştır. Kapatılacak eklemeler: isim ipucu, iki geçiş, boşluk doldurma ve uydurma temizliği. Çıktıyı `*.plain.words.json` olarak kaydet. Bu döküm F adımında `text_plain_whisper` koşulu olarak kullanılacak.

### D. Özellikler (`scripts/features.py`)
- **Ses (dondurulmuş):** Aday penceresi ve iki yanından 1'er saniye için çok dilli bir SSL kodlayıcı kullan (öneri: `facebook/wav2vec2-xls-r-300m`, orta katman, ortalama havuzlama).
  - Ek olarak el yapımı prozodik özellikler: süre, RMS, sessiz oran, f0 ortalaması ve eğimi (pyin), spektral düzlük, öncesindeki ve sonrasındaki duraklama.
  - Bu ikisini ayrı bloklar olarak kaydet.
- **Metin (dondurulmuş):** Adayla örtüşen sözcükler ve ±10 sözcük bağlam (`[ADAY]` işaretiyle) için Türkçe BERT kullan (öneri: `dbmdz/bert-base-turkish-cased`, ortalama havuzlama).
  - Ek sözcüksel özellikler: dolgu listesinde mi, önceki 30 s içinde sıralı sözcük benzerliği, adayda sözcük var mı.
- **Kesin kural:** Metin bloğunda **hiçbir zaman, süre veya duraklama alanı olmayacak.** Zaman yalnızca hangi sözcüklerin seçileceğini belirlemek için kullanılır. Claude bunu test edecek.
- Çıktı: `data/derived/features/{audio_ssl,audio_pros,text_bert,text_lex}.npy` ve `cand_id` sırası.

### E. Modeller (`scripts/train_eval.py`)
- L2 lojistik regresyon (standardizasyon ve PCA 128 dahil). C değeri geliştirme setindeki çapraz doğrulamayla seçilir. Sistemler:
  1. `cutback`: tüm adayları kabul eder (rakibin kendisi).
  2. `rule_dur`: süre ve RMS eşiğiyle çalışan kural. Eşik geliştirme setinde ayarlanır.
  3. `audio`: audio_ssl + audio_pros
  4. `text`: text_bert + text_lex
  5. `early`: dört bloğun birleşimi
  6. `late`: audio ve text olasılıkları üzerinde, iç çapraz doğrulamayla eğitilen ikinci bir lojistik regresyon
  7. Ablation: `early - audio_ssl`, `early - text_bert`, `text_lex only`
- Eşik geliştirme setinde ayarlanır (editör düzeltmesi/10 dk en küçük olacak şekilde), sonra dondurulur.
- 5 tohum. Stokastik bir adım yoksa bunu açıkça yaz.
- Çıktı: `results/predictions/<system>_<condition>_<seed>.jsonl`. Alanlar: `cand_id, system_id, modalities, condition_id, seed, score, threshold, pred`.

### F. Dayanıklılık koşulları (yalnız tahmin aşamasında; eğitim temiz veriyle)
- `text_missing`: metin bloğu boş. `early` modeli audio'ya geri düşmeli. Bu davranışı açıkça tanımla.
- `text_small_asr`: küçük modelle üretilmiş döküm.
- `text_plain_whisper`: Recut Türkçe eklemeleri olmadan üretilmiş döküm. Bu koşul, Eren'in kendi transkript hattının karar modeline katkısını gösterir.
- `text_shuffled`: aynı bölümde, aynı aday sözcük durumuna sahip başka bir adayın metniyle değiştir (100 karıştırma).
- `audio_noise_10db`: aday pencerelerine 10 dB SNR'de beyaz gürültü ekle.

### G. Kaynak ölçümü
- Her aşama için duvar saati, tepe RAM ve gerçek zaman katsayısı. Makine bilgilerini de kaydet.
- Çıktı: `results/resources.csv`.

### H. Demo
- MECRA 4'ten 2–3 dakikalık bir pasaj seç.
- Üç sürüm render et: Cutback, model, Eren'in son kurgusu (aynı geçiş ve crossfade ayarıyla).
- Bir başarılı ve bir başarısız örnek seç (başarısız örnek için `text_small_asr` koşulu da kullanılabilir).
- Çıktı: `demo/`.

## 3. Önce yapılacaklar ve haber noktaları
1. A ve B adımlarını çalıştır, `candidate_stats.csv` ve `final_sequence_check.csv` dosyalarını Eren'e göster. Bu iki dosya planın yapılabilir olup olmadığını belirler.
2. Ardından C, D ve E adımlarını yalnız geliştirme setinde çalıştır. Test setine dokunma.
3. Claude'un puanlayıcısı ve sızıntı denetimi bittikten sonra Eren testi tek seferde açar.

## 4. Her teslimde bildir
Değişen dosyalar, çalıştırılan komut, süre, test sonucu ve açık sorunlar.

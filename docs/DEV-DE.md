# MECRA geliştirme deneyi

A ve B2 dosyaları hazırken depo kökünde Python 3.12 ile çalıştırılır. Ham veriler,
dökümler, model ağırlıkları ve gömmeler yereldir. Geliştirme betiği, sıralı B2
dosyalarındaki geliştirme bölümünün son satırında durur. Cutback tahminleri için
ilk iki bölümün sonunda durur. Puanlayıcı yalnızca bu alt dosyaları görür.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-de.txt
.venv/bin/python -m pip install --target .venv/train-packages --no-deps numpy==2.3.5
bash scripts/run_dev.sh
```

NumPy 2.2.6, librosa ve numba ile özellik çıkarmada kullanılır. Eğitimde
matris çarpımı uyarılarını önlemek için 2.3.5 ayrı yüklenir. Eğitim ve
yapay veri kontrolleri RuntimeWarning durumunda durur.

## Yerel ağırlıklar

* `data/raw/models/bert` altında dbmdz/bert-base-turkish-cased
  (`b6e1de16c983e0f2c70664591ea3f22810072608`) sürümünün config.json,
  vocab.txt, tokenizer_config.json ve model.safetensors dosyaları kullanılır.
* `data/raw/models/xlsr` altında facebook/wav2vec2-xls-r-300m
  (`1a640f32ac3e39899438a2931f9924c02f080a54`) sürümünün config.json,
  preprocessor_config.json ve pytorch_model.bin dosyaları kullanılır.

## Birimler ve özellikler

`scripts/dev_data.py` geliştirme verisini ayırır. Sözcük oranlarının paydası
MECRA 1–3'te belirsizlik ve içerik maskesinden sonra kalan etiketli kullanımlardır.
Noktalama temizliği ve Türkçe küçük harf dönüşümü B2 ile aynıdır. Yalnızca
en az 20 kullanımı olan sözcükler raporlanır. Bu oranlar modele girdi olmaz.

`scripts/features.py` birim listesindeki bütün geliştirme satırlarını
`cand_ids.json` sırasında işler. Dondurulmuş XLS-R'nin 12. katmanının geçerli
kareleri, birim ve her iki yanındaki yarım saniye üzerinde ortalanır.
Prozodide sözcük süresi, enerji, sessiz oran, pYIN ile temel frekans ortalaması
ve eğimi, spektral düzlük, komşu birimlere uzaklık, bağlamın enerjisi ve
sessiz oranı vardır. Ses perdesi yoksa iki perde özelliği sıfırdır.

BERT girişi önceki ve sonraki onar sözcük ile [ADAY] belirteçleri arasındaki
hedefi içerir. Sözcüksüz birim [MASK] ile gösterilir. Modelin kendi sözcük
dağarcığı kullanılır. Son katman ortalamasına dolgu konumları, CLS ve SEP
dahil edilmez. `text_lex` dört ikili gösterge taşır. Bunlar dolgu sözcüğü,
önceki beş sözcükte tekrar, önceki 30 saniyede tekrarlanan ikili veya üçlü
sözcük dizisi ve yazıya geçmemiş ses türüdür. `is_untranscribed` yalnızca
`kind == "voiced_gap"` eşitliğidir. Metin bloğunda sayısal süre bulunmaz.

## Eğitim

Her dış katmanda bir geliştirme bölümü ayrılır. Diğer iki bölümden biriyle
öğrenilen model diğerini tahmin eder ve roller değişir. Bu iki tahmin kümesi
bir araya getirilir. L2 lojistik regresyonda C ve olasılık eşiği, aynı toplam
kayıt süresi üzerinde hata sayısını en aza indirir. Eşitlikte küçük C ve
daha az kesim tercih edilir. Ölçekleme ve her gömme bloğu için 128 bileşenli
rastgele PCA ilgili iç veya dış eğitim satırlarında öğrenilir. Küçük el yapımı
bloklar ayrıca standartlaştırılır. Tohumlar 0–4 PCA'yı değiştirir. Sözcüksel
model deterministiktir ve beş tohumda aynı sonucu verir. Kurallar ve Cutback
birer kez hesaplanır.

Geç birleştirme, iç katmanların bölüm dışı ses ve metin olasılıklarıyla eğitilen
ikinci bir lojistik regresyondur. C değeri 1 olarak sabittir. Bu birleştiricinin
eşiği kendi eğitim satırlarındaki skorlarından öğrenilir. Dış bölüm hiçbir
eşiğe katılmaz. Süre ve RMS kuralı için iki üst sınır dış eğitim örneklerinin
kantilleri üzerinde seçilir. Dolgu kuralı sesli boşluk, dolgu listesi veya
ardışık tekrardaki ilk sözcüğü keser. Cutback+early, Cutback ile erken
birleştirme tahminlerinin birleşimidir. Sabit kararlar için skor 0 veya 1'dir.

## Puanlama

`scripts/score_dev.py` değerlendirme dosyalarını sadece komut satırından
çalıştırır. Her alt kümenin tam komutu ilgili .log dosyasındadır.
Ana sonuç MECRA 2'dir. MECRA 1 yaklaşık başlangıç dizisine dayanan ek
kontroldür. MECRA 3 yalnızca geliştirme modelleri ve bağımsız üç bölümlük
genel tabloya katılır. MECRA 3'te Cutback temelli bir alt küme oluşturulmaz.

Kalan kümede Cutback tahmini sıfır olan satırlar kullanılır. Eşikler ve
tahminler aynıdır. Payda bölümün ham süresidir. Cutback bu kümede hiçbir
birimi kesmez. Erken birleştirme ve Cutback+early kalanlarda aynı kararı verir.
`systems.csv` tohum ortalamalarını ve standart sapmayı gösterir. Puanlayıcının
180 saniyelik pencerelerle 2000 tekrar üzerinden hesapladığı eşleştirilmiş
bootstrap aralıkları her tohum için ayrı raporlanır. Tohumlar bağımsız bölüm
gibi sayılmaz. `incremental.csv` içindeki negatif fark daha az düzeltmedir.
Beş tohumun ortalaması için ayrı bir güven aralığı hesaplanmaz.

Komutlar geliştirme sonuçlarıyla sonlanır. Test için model ya da eşik seçilmez.


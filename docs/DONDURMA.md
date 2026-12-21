# Tek metin deneyi, dondurma ve dayanıklılık

## Dondurma kararı

`results/v1` geliştirme çalışmasının kopyasıdır. İlk dosyalar da yerinde kaldı.
`results/v2` aday gömmesi ve düzleştirilmiş sözcük olasılığı eklenen tek denemedir.
Sürüm seçiminde yalnız `eval/dev123/scores_dev.csv` içindeki temiz early
satırlarının beş tohum ortalaması kullanıldı. Daha düşük düzeltme sayısı kazanır.
Eşitlikte v1 korunur. Aynı sürüm bütün dondurulmuş sistemler için geçerlidir.

Ana karar early, pratik karar Cutback ile early kararlarının birleşimidir.
Tek kipli karşılaştırmalar audio ve text'tir. Dondurulmuş model paketleri
`results/frozen/seed_*.joblib` altındadır. Her pakette ölçekleyiciler,
PCA dönüşümleri, model katsayıları ve eşikler bulunur. Paketler Git'e girmez.
Her tohum ve sistemde üç dış katmanın eğitiminde seçilen eşiklerin ortancası
kullanıldı. C için de aynı kural uygulandı. Yeniden eğitimde bütün puanlanabilir
geliştirme birimleri kullanıldı. Bu paketler geliştirme puanlarını hesaplamak için
kullanılmadı. Dondurma işlemi mevcut yapılandırmayı değiştirmeyi reddeder.

```sh
shasum -a 256 -c configs/frozen.sha256
PYTHONPATH="$PWD/.venv/train-packages:$PWD/scripts" .venv/bin/python -B -c 'from freeze_dev import verify; verify()'
```

İkinci kontrol, yapılandırmada kayıtlı manifestoyu ve manifestodaki her dosyayı doğrular.

## Metin deneyi

Aynı Türkçe BERT modelinin aynı ileri geçişinde iki [ADAY] işareti arasındaki
alt sözcüklerin son katman vektörleri ortalandı. İşaretler bu ortalamaya
katılmaz. Sözcüksüz birim için [MASK] konumu kullanılır. Bağlam ortalaması
v1 ile karşılaştırıldı. Yeni blok ayrı 128 bileşenli PCA ile işlendi.
BERT çıkarma deneyinde her iki BERT bloğu da çıkarıldı. Sözcük oranı
sözcüksel özelliklerle birlikte kaldı.

Hedef kodlama (kesilen + 20 × eğitim önseli) / (kullanım + 20) biçimindedir.
Sözcük görülmediyse veya birim sözcüksüzse eğitim önseli kullanılır.
Dışarıdaki bölümün girdileri yalnız eğitim bölümlerinin tablosuna bakar.
Eğitim satırları için ilgili satırın bütün bölümü dışarıda bırakılır.
Tek bölümlü iç eğitim katmanında hem sözcük sayımlarından hem önselden
satırın kendisi çıkarılır. Genel sözcük istatistikleri modele girdi olmaz.
Ters etiket ve öz etiket testleri `results/v2/dev/tests.log` dosyasındadır.

## F ve hata analizi

F deneyleri seçilen sürümün temiz dış katman modellerini yeniden kurar.
Her tohumda temiz skorların, eşiklerin ve kararların önceki tahminlerle
uyumu denetlenir. Koşullarda yeni eğitim veya eşik araması yapılmaz.
Cutback kararları B2'deki sabit kararlardır. MECRA 3 Cutback içeren
tabloların ve kalan birimlerin dışındadır.

* Metin yokken early ve late, audio modelini onun kendi eşiğiyle kullanır.
  Yalnız metin modelinin bu koşulda sonucu yoktur.
* Düz ve küçük Whisper koşullarında birim ve etiketler sabittir.
  Zamanı birimle kesişen alternatif sözcükler hedefe, iki yandaki onar
  sözcük bağlama girer. Örtüşme yoksa [MASK] kullanılır.
* Karıştırmada her bölüm ve birim türü içinde sabit noktası olmayan 100
  permütasyon kullanılır. Aynı permütasyonlar beş tohumda ortak kullanılır.
  Birimin iki metin bloğu birlikte taşınır. Doğrusal modelin metne ait
  karar katkısı yer değiştirdiği için tekrar PCA öğrenilmez.
* Her birim ve iki yanındaki yarım saniyeden oluşan pencereye 10 dB SNR
  düzeyinde beyaz gürültü eklenir. XLS-R, enerji, sessiz oran, spektral
  düzlük ve pYIN yeniden hesaplanır. Süre, duraklama sınırları ve ses
  eşikleri sabit kalır. SNR denetimi `results/v2/noise_check.csv` içindedir.
* Tahminler `results/robustness/predictions` altında tutulur. Karıştırma
  tekrarları aynı klasörde aday sırası, satır indeksleri, olasılıklar,
  eşikler ve kararlarla birlikte sıkıştırılmış NumPy dosyalarındadır.
  Her tekrarın sayımı `runs.csv` içindedir. Bağımsız komut satırı
  puanlayıcısı dört tekil koşulun ve ilk permütasyonun nokta tahminlerini
  ayrıca denetler. Bu denetimden güven aralığı çıkarılmaz.
* Örtüşme için kesilmemiş Premiere dizilerinden kaynak hizaları çıkarılır.
  Diğer mikrofonun sözcükleri ve yazıya geçmemiş sesli bölgeleri konuşma
  tahmini olarak kullanılır. Herhangi bir pozitif süre birincil ölçüttür.
  En az yarı süreyle örtüşme ikinci kontroldür. Nefes, sızıntı veya
  hatalı sözcük zamanları sınıflamayı etkileyebilir. Odak birimlerinin
  yalnız puanlanabilir olanları sayılır. Payda her grubun birim sayısıdır.

## Çalıştırılan betikler

D ve E ortamı için DEV-DE.md geçerlidir. İlk aşamada `features_v2.py clean small plain`,
`noise_dev.py pros` ve `noise_dev.py ssl` çalışır. Eğitim ortamında sırasıyla
`verify_v2.py`, `train_v2.py`, `verify_v2.py --predictions`, `score_v2.py`,
`freeze_dev.py`, `overlap_dev.py`, `robustness_dev.py`, `compare_dev.py`
ve `audit_f.py` kullanılır. Girdiler hazır bir geliştirme kopyası, önceki
puanlama ve B2 Cutback tahminlerinin geliştirme bölümüdür. Yeni bir deney
için ayrı çalışma kopyası kullanın.


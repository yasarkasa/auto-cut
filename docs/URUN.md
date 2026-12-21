# podcast_cut_tr

Tek WAV dosyasını yerel olarak işler. Ürünün tek karar modeli `early`. Cutback, Premiere, yayımlanmış ses, ayrı mikrofonlar ve etiketler ürünün girdileri arasında yoktur.

## Kullanım

Bu Mac’te proje kökünde sanal ortamı bir kez etkinleştirin.

```sh
source .venv/bin/activate
```

Her kayıt için tek komut yeterlidir.

```sh
python -m podcast_cut_tr edit girdi.wav --out cikti/
```

Sanal ortam etkinleştirilmeden de `.venv/bin/python -m podcast_cut_tr edit girdi.wav --out cikti/` çalışır. Boşluklu dosya adlarını tırnak içine alın. Aynı hedef dizinin kullanılması önceki üç çıktının üzerine yazar. Girdi dosyası korunur.

- **kurgu.wav** tek kanal, 24 bit PCM, kaynak örnekleme hızı. Stereo girdinin iki kanalı eşit ağırlıkla toplanır. Model için ayrı 16 kHz kopya kullanılır. Süreye yapay bir sınır konmadı. Büyük çıktılar RF64 kullanır. Kullanılabilir bellek, disk ve Recut motorunun çalışma kapasitesi doğal sınırlardır.
- **kesimler.csv** kaynak saniyeleri ve örnekleri ile başlangıç (dahil), bitiş (hariç), sözcük, ortalama kesme olasılığı, neden, birim kimliği ve kesme yönündeki oy sayısını içerir. `early_word` sözcük, `early_voiced_gap` döküm dışı ses, `pause` duraklamadır. Duraklama satırında model skoru boş kalır.
- **calisma.json** süreler, gerçek zaman katsayısı, süreç başına en yüksek RSS, yazılım sürümleri, hash kayıtları ve ayarları içerir. RTF geçen sürenin ham ses süresine bölümüdür. Özellik çıkarma işleri paralel yürüdüğünden satır süreleri toplanmaz.

## İşleyiş

1. Yerel Recut Türkçe motoru large-v3-turbo, sessizlik atlama ve tek kanal dolgu geçişiyle çalışır. Bölüme özgü ad ipucu verilmez. Sözcüklere, dışında kalan en az 150 ms uzunluğundaki etkin ses bölgeleri eklenir.
2. Dondurulmuş v1 bağlam BERT’i, sözcüksel özellikler, XLS-R ve prozodi kullanılır. Her tohum kendi kayıtlı eşiği ile oy verir. En az üç kesme oyu alan birim kesilir. CSV’deki ortalama olasılığa ayrıca eşik uygulanmaz.
3. Tutulan sesli birimler arasında kalan duraklama `configs/pause.json` üst sınırını aşarsa ortanca hedefe kısalır. Kayıt başı ve sonu için ayrıca bir sessizlik kuralı yoktur. Bitişik kesimler birleştirilir. Geçiş 10 ms doğrusal çapraz geçiştir. Çok kısa parçalar için iki komşu parçanın yarısını aşmayacak şekilde kısalır.
4. Ürün sözcük ve duraklama düzenler. Editörün uzun içerik çıkarma, müzik, miksaj veya konuşmacıları bağımsız susturma kararlarını üretmez. Konuşma tespit edilemezse ham ses tek kanala çevrilerek korunur.

## Yerel bağımlılıklar

Mevcut `.venv`, çıkarım için `.venv/train-packages` NumPy katmanı, `data/raw/models/{bert,xlsr}`, `results/frozen/manifest.json`, beş yerel joblib dosyası, `configs/frozen.json` ve hash dosyası, `configs/pause.json`, orijinal özellik betikleri, Recut Türkçe motoru ve modeli gerekir. Büyük ağırlıklar Git dışında tutulur. Motor yolu ve model dizini `podcast_cut_tr/recut.py` içindedir. Motor dosyaları yerinde değiştirilmez.

Denetim için isteğe bağlı `--audit DİZİN` kullanılır. Ayrı girdi için ayrı dizin gerekir. Döküm, ses kopyası, gömmeler ve kararlar orada tutulur. Standart komutta geçici dosyalar işlem sonunda temizlenir. Kullanım koşulu ölçümünde önceden başlatılmış aynı Recut adımının girdi, motor ve çıktı hash’leri doğrulanır. Toplam süreye döküm eklenir. Bu işlem dışında sonuçlar önbellekten alınmaz.

Birim testleri `python -m unittest -v podcast_cut_tr.test_edit` ile çalışır. [Tek kanallı kullanım koşulu raporu](../results/deploy/README.md).

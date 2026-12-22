# Codex görevi 6: uygulama, gömülü Recut Türkçe ve iki ürün özelliği

Depo: `podcast-cut-tr/` (`main` = `d6df9b1`, GitHub'da private).
Bu görev **test sonrası ürün işidir.** Dondurulmuş modeller (`results/frozen/`), eşikler ve raporlanmış sonuçlar değişmez. Yeni model eğitme. `evaluation/` dosyalarına dokunma. Push yok.

## Neden
`podcast_cut_tr/recut.py` şu an Recut Türkçe'yi yerel `Recut Türkçe/Kaynak` yolundan dışarıdan çağırıyor. Model de `Library/Application Support/Recut Türkçe/Model/` altından okunuyor. Bu yüzden ürün başka bir bilgisayarda çalışmaz. README'deki "runnable example" de bu haliyle yeniden üretilemez. Eren ürünü tek başına çalışan bir uygulama yapmak istiyor.

## A. Recut Türkçe'yi pakete göm
1. Recut Türkçe motorunun gerekli kaynak dosyalarını (`motor/transkript.py` ve bağımlı olduğu modüller) `podcast_cut_tr/asr/` altına kopyala. Kaynağın yolunu ve SHA-256 değerlerini `podcast_cut_tr/asr/SOURCE.md` dosyasına yaz. Recut Türkçe Eren'in kendi aracıdır, MIT kapsamına girebilir.
2. Harici Python (`build/python/bin/python3.12`) kullanma. Motor, paketin kendi ortamında `import` ile çalışsın. `mlx-whisper` sürümünü `requirements` dosyasında sabitle.
3. Model: `whisper-large-v3-turbo` MLX ağırlıkları ilk çalıştırmada Hugging Face'ten **sabit bir revision** ile indirilsin ve önbelleğe alınsın. Yerel Recut Türkçe model klasörü varsa onu kullanmak yalnız isteğe bağlı olsun (`--asr-model` gibi bir seçenekle). Model dosyası Git'e girmez.
4. **Eşdeğerlik testi:** `examples/tipik_ham.wav` ve MECRA 4 tek kanal girdisi için eski dış çağrının ve yeni gömülü motorun `words.json` çıktılarını karşılaştır. Sözcükler ve zamanlar birebir aynı olmalı. Değilse farkı say ve raporla, sonra dur.

## B. İki küçük ürün özelliği
1. **Kesim yoğunluğu:** `--yogunluk temkinli|normal|cesur`. Bu ayar 5 modelin oy eşiğini sırasıyla 4/5, 3/5 ve 2/5 yapar. `normal` mevcut davranıştır ve varsayılan olarak kalır. Yeni eğitim yok. Üç ayarın etkisini MECRA 4 tek kanal, POSER 0 ve POSER 2+1 üzerinde düzeltme/10 dk, kesim F1 ve çıktı/editör uzunluğu olarak ölç. Sonucu `results/deploy/density.csv` dosyasına "post-hoc product setting" etiketiyle yaz.
2. **Gürültü uyarısı:** Girdinin konuşma/gürültü oranını basit bir yöntemle tahmin et (örneğin konuşma çerçevelerinin RMS'i ile en sessiz %10 çerçevenin RMS'i arasındaki dB farkı). Eşiğin altındaysa çıktıyı yine üret, ama `calisma.json` dosyasına ve ekrana Türkçe bir uyarı yaz: "Kayıt gürültülü, kesimler azalabilir." Eşiği MECRA 1–3 ve POSER'in ölçülen değerleriyle, 10 dB gürültü testinin değerlerini ayıracak şekilde seç. Değerleri `results/deploy/noise_estimate.csv` dosyasına yaz.

## C. Birden çok kayıt (konuşmacı başına mikrofon)
Kullanıcı aynı anda kaydedilmiş birden çok dosya yüklerse (her konuşmacıya bir dosya):
- Dosyalar aynı örnekleme hızında olmalı, süreleri arasındaki fark ≤ 0,5 s olmalı. Değilse anlaşılır bir hata ver.
- Her dosya ayrı ayrı yazıya dökülür ve ayrı ayrı oylanır. Bu, modelin eğitildiği duruma daha yakındır.
- Bir zaman aralığı ancak **her** kanalda ya "kes" kararı verilmişse ya da o kanal sessizse kesilir. Bir kanalda tutulacak konuşma varsa o aralık kesilmez.
- Duraklama kuralı, karışım üzerinde uygulanır. Çıktı tek bir karışım `kurgu.wav` olur. İstenirse kanal başına kurgulanmış dosyalar da üretilir.
- MECRA 4'ü iki ayrı dosya olarak verip skorunu tek kanal sonucuyla (82,1) karşılaştır. `results/deploy/multitrack.csv` dosyasına "post-hoc" etiketiyle yaz.

## D. Basit arayüz
- `python -m podcast_cut_tr app` komutu yerel bir web arayüzü açsın (`127.0.0.1`, tarayıcı otomatik açılsın). Ağa açık dinleme yapmasın.
- Tek sayfa, Türkçe:
  - bir veya birden çok WAV için sürükle-bırak alanı,
  - yoğunluk seçimi (Temkinli / Normal / Cesur),
  - "Kurgula" düğmesi,
  - ilerleme göstergesi (döküm, özellikler, karar, birleştirme),
  - sonuçta: oynatıcı, `kurgu.wav` indirme, kesim listesi indirme, "ham süre → kurgu süresi" özeti, varsa gürültü uyarısı.
- Bağımlılığı az tut. Python standart kütüphanesi veya tek bir küçük web kütüphanesi kullan. Dosyalar yalnızca yerelde işlenir, hiçbir şey dışarı gönderilmez (model indirme hariç).
- macOS'ta çift tıklanarak açılan bir başlatıcı (`Podcast Kurgu.command` yeterli) ekle.

## E. Kapanış
- Testler: tek dosya, iki dosya, uyumsuz süre, sessiz dosya, gürültü uyarısı, üç yoğunluk ayarı.
- README'ye "Uygulama" bölümü ekle. Bölüm kurulum, ilk çalıştırmada model indirme süresi ve disk ihtiyacını anlatsın, bir de ekran görüntüsü içersin (`docs/app.png`).
- `scripts/check_public.py` ve temiz klon doğrulaması (83 satır) yine geçmeli.
- Tek commit: `app, embedded ASR, density and noise warning (post-test)`. Push etme.

## Bitince bana (Eren'e) şunu ver
- Eşdeğerlik testinin sonucu.
- `density.csv`, `multitrack.csv` ve `noise_estimate.csv` tabloları.
- Uygulamanın ekran görüntüsü yolu.
- Yeni bir Mac'te kurulumdan ilk çıktıya kadar gereken komutlar ve süre.
- Commit kimliği.

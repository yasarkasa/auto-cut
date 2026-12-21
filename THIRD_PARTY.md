# Kullanılan yazılımlar ve önceki çalışma

## Recut Türkçe

Sözcük zamanlı ana dökümler, Eren’in önceki çalışması Recut Türkçe’nin
`Kaynak/motor/transkript.py` dosyası ve uygulama için kurulmuş Python ortamıyla
üretilebilir. Üründeki [gömülü motor](podcast_cut_tr/asr/SOURCE.md) Recut Türkçe’den alınmıştır. Model ağırlıkları Git’e girmez. Aşağıdaki harici çağrı özgün araştırma hattına aittir.
`scripts/transcribe.py` motoru ayrı bir süreçte çağırır. Bölüm ve konuşmacı
adları ile mevcut MECRA ve genel ad kütüphanesi ipucu olarak kullanılır.
Çok mikrofonlu çalışma akışında sessizlikler geçici olarak atlanır ve zaman
damgaları kaynak kayda geri taşınır. İki konuşmacının dökümleri tamamlandıktan
sonra motorun `--dolgu` işlemi uygulanır.

## Karşılaştırma dökümleri

Aynı Python ortamındaki `mlx-whisper` ve yerel large-v3-turbo ağırlıkları
düz koşul için kullanılır. Diğer koşulun ağırlıkları
[mlx-community/whisper-small-mlx](https://huggingface.co/mlx-community/whisper-small-mlx/tree/45f3915923c7a79a5a5b5a7d909d39aeb0e5630e)
deposunun sabitlenmiş sürümündeki `weights.npz` ve `config.json` dosyalarıdır.
İkisi de `data/raw/models/whisper-small/` altında tutulur.
Her iki karşılaştırmada aynı 16 kHz mono PCM verisi beşer dakikalık bloklar
halinde doğrudan MLX Whisper'a verilir. Ad ipucu, sessizlik atlama,
yeniden dinleme, uydurma temizliği ve dolgu ekleme kapalıdır.

## Çalıştırma

Depo kökünde Python 3.12 ve NumPy ile çalıştırılır.

```sh
python3 -B scripts/transcribe.py recut plain small
python3 -B scripts/test_units.py
python3 -B scripts/build_units.py
```

Tamamlanmış dökümler ve süre kayıtları varsa aynı komut bunları atlar.
Girdi veya model değiştiğinde yeni bir çalışma dizini kullanın.
`results/resources.csv` içindeki RTF, işlem süresinin ilgili mikrofonun
ham kayıt süresine oranıdır. `decode` bir kez yapılan ortak dönüşüm,
`recut` ana motor, `fillers` ise iki konuşmacıdan yararlanan son geçiştir.
Alt süreçlerin en yüksek yerleşik bellek kullanımı macOS time -l ile bayt
olarak ölçülür. Ortak ses dönüşümü ana süreçte yapıldığı için bu satırda
bellek alanı boş kalır.


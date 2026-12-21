# Yapay zekâ kullanımı

Codex, A ve B aşamalarındaki Premiere verisi çıkarma ve aday üretme
betiklerini, C aşamasındaki çağrı ve ölçüm kodunu, B2 birim üretimini
ve bunların kontrollerini hazırladı. Görev belgeleri ve bağımsız
değerlendirme kodu Claude tarafından hazırlandı.

Recut Türkçe bu çalışmadan önce geliştirilmiş bir döküm aracıdır.
Motor değişiklik yapılmadan kullanılır. Whisper dökümleri otomatik
üretilir. Geliştirme etiketleri doğrulanmış Premiere son kurgu
aralıklarından hesaplanır. Test bölümünün son kurgusu B2'de okunmaz.

Birim sınırları ana Recut Türkçe dökümü ve ses enerjisinden gelir.
Sesli boşluklar için 10 ms karelerde sözcük içi ortanca RMS düzeyinin
15 dB altı kullanılır. Eşik −60 dBFS altına düşmez. Sözcükleri
aşmadan en çok 30 ms boşluk birleştirilir ve en az 150 ms etkin ses
aranır. Bu ölçüm gürültüyü veya mikrofon sızıntısını da yakalayabilir.
Bir Cutback tahmininin pozitif olması için birimin en az yarısı
başlangıç dizisinde kaldırılmış olmalıdır. Her iki kesim hesabı da
kaynak zamanında yapılır. En sık kesilen sözcükler sayılırken Türkçe
küçük harf dönüşümü yapılır ve dış noktalama işaretleri temizlenir.


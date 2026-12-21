# Tek karışık kanaldan otomatik kurgu

**Ana sistem tek başına early.** Recut Türkçe dökümünden çıkarılan sözcükler ve sesli boşluklar için dondurulmuş beş v1 modeli kullanıldı. Her model kendi eşiğiyle karar verdi. Üründe en az üç kesme oyu kesim sayıldı. Yeni eğitim veya eşik seçimi yapılmadı.

## İlk MECRA 4 testi · İki ayrı mikrofon

| Rol | Sistem | Düzeltme / 10 dk | %95 GA |
|---|---:|---:|---:|
| Ana | early | 86,35 | 71,53 – 99,94 |
| Rakip | cutback | 18,03 | 9,17 – 27,67 |
| İkincil | cutback+early | 21,24 | 14,50 – 29,06 |

Bu tabloda öğrenilmiş sistemlerin beş tohum ortalaması gösteriliyor. Cutback başlangıcı en eski otomatik kayıt olduğu için güvenilirliği düşük. Önceden düzenlenmiş olabilir. Cutback sadece rakip olarak raporlandı. Ürünün çalışma hattında kullanılmıyor. [Ayrıntılı ilk rapor](../../post-hoc/README.md)

## Kullanım koşulu · Tek kanal

MECRA 4 daha önce açılmış bir bölümde yeni kullanım koşuludur. Karışık kayıtta birimler yeniden çıkarıldığı ve oylama kullanıldığı için ilk testle doğrudan fark hesabı yapılmamalıdır. POSER kayıtları tek cihazdan geliyor. Ürün stereo girdileri eşit ağırlıklı tek kanala indiriyor.

| Kayıt | Birim | Belirsiz | İçerik | Puanlanan | Kesik | Yanlış kesim | Kaçan | Düzeltme / 10 dk | %95 GA | Kesim F1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| MECRA 4 | 13309 | 817 | 2905 | 9587 | 1561 | 113 | 670 | 82,07 | 68,12 – 94,62 | 0,695 |
| POSER 0 | 4406 | 224 | 91 | 4091 | 188 | 90 | 78 | 55,55 | 41,52 – 74,39 | 0,567 |
| POSER 2+1 bonus | 5312 | 261 | 147 | 4904 | 228 | 90 | 107 | 51,97 | 36,41 – 73,85 | 0,551 |

Her birim baskın mikrofondaki kaynak aralığına göre etiketlendi. MECRA 4’te baskınlık ölçüsü, aynı zaman aralığında iki orijinal mikrofondan hangisinin ortalama kare enerjisinin yüksek olduğudur. Mikrofon kazancı, sızıntı ve eşzamanlı konuşma bu kestirimi etkileyebilir. POSER’da tek kaynak kullanıldı.

En az yarısı çıkarılan birimler kesik, tamamı tutulanlar korunmuş sayıldı. Kısmi belirsizlikler ve en az 10 saniyelik içerik kesiminin tamamen içinde kalanlar puan dışı. Payda ham kayıt süresidir. Puanlar bağımsız evaluation/score.py komutundan alındı. Her kayıt için 180 saniyelik pencerelerle 2.000 bootstrap örneklemesi yapıldı. Bu aralıklar kayıt içi değişkenliği gösterir. Model oy payı puanlayıcıya verilen skordur. Puanlayıcıdaki seed 0 tek birleşik karar dosyasının kimliğidir.

Düzeltme ölçütü birim kararlarını değerlendirir. Duraklamalar ve çıkışın toplam süresi aşağıda ayrıca ölçülmüştür.

## Süre ve kaynaklar

| Kayıt | Ham | Eren | Ürün | Ürün / Eren | Çalışma (sn) | RTF | Tepe RSS (MiB) |
|---|---:|---:|---:|---:|---:|---:|---:|
| MECRA 4 | 01:35:24 | 00:51:58 | 01:01:46 | 1,189 | 487,56 | 0,0852 | 3328,2 |
| POSER 0 | 00:30:15 | 00:25:57 | 00:24:29 | 0,944 | 283,52 | 0,1562 | 2248,9 |
| POSER 2+1 bonus | 00:37:54 | 00:32:57 | 00:31:39 | 0,961 | 260,66 | 0,1146 | 1058,9 |

Eren süresi doğrulanmış Premiere dizisinin tamamıdır. Ürün uzun içerik kararları veya yayın müziği ekleme gibi işlemler yapmıyor. Süre oranı bunları da yansıtır. Önceden başlatılmış Recut adımı hash doğrulamasıyla kullanıldı ve süresi dahil edildi. Eşzamanlı çalışan işlerin etkisi ölçümlere dahildir. Tepe RSS süreçler arasındaki en yüksek tek süreç değeridir. macOS süreç bellek ayak izi farklı bir ölçümdür ve calisma.json içinde ayrıca belirtilmiştir. GPU çalışmaları nedeniyle bu değer RSS’den yüksek olabilir.

## Duraklama kestirimi

MECRA 1–3 son kurgularında, tutulan sözcük parçaları zaman çizelgesine taşındı. İki izdeki örtüşmeler birleştirildi. Baş ve son hariç pozitif aralıkların tümü birlikte sayıldı. 2235 aralıktan ortanca 140 ms ve 90. yüzdelik 300 ms olarak kestirildi. Üst sınırı aşan iç duraklamalar hedefe kısaltılır. Korunan sesli bölgeler bölünmez. Bu betimsel bir kestirimdir.

| Kayıt | Sürüm | Adet | Ortanca (ms) | P90 (ms) | P95 (ms) | Toplam (sn) |
|---|---:|---:|---:|---:|---:|---:|
| MECRA 1–3 | Eren | 2235 | 140 | 300 | 390 | 386,09 |
| MECRA 4 | Ham | 1840 | 320 | 1200 | 1640 | 985,93 |
| MECRA 4 | Eren | 1184 | 140 | 320 | 460 | 215,61 |
| MECRA 4 | Ürün | 1726 | 140 | 350 | 538 | 349,15 |
| POSER 0 | Ham | 540 | 200 | 842 | 1172 | 225,97 |
| POSER 0 | Eren | 539 | 180 | 460 | 522 | 121,89 |
| POSER 0 | Ürün | 514 | 160 | 480 | 567 | 121,69 |
| POSER 2+1 bonus | Ham | 754 | 260 | 1000 | 1400 | 314,47 |
| POSER 2+1 bonus | Eren | 720 | 200 | 600 | 860 | 205,67 |
| POSER 2+1 bonus | Ürün | 717 | 200 | 584 | 840 | 202,85 |

Karşılaştırma aynı ham dökümdeki sözcük aralıklarının her sürümün gerçek zaman çizelgesine taşınmasıyla yapıldı. Bu aralıklarda sözcüksüz sesler bulunabilir. Korumaya alınmış sesli bölgeler nedeniyle ölçülen sözcük arası aralıklar kuraldaki sınırı aşabilir.

## POSER son dizi denetimi

| Bölüm | Dizi | Proje (sn) | Yayın (sn) | Kayma (sn) | RMS korelasyonu | Dakika ortancası |
|---|---:|---:|---:|---:|---:|---:|
| POSER 0 | ZOOM0665 - RoughCut | 1556,917 | 1556,976 | 0,04 | 0,8446 | 0,8827 |
| POSER 2+1 bonus | ZOOM0667 - RoughCut | 1977,125 | 1977,192 | 0,04 | 0,8015 | 0,8276 |

Her dizinin ZOOM kliplerinden kurulan ses zarfı yayımlanmış MP3’ün çözülen örnekleriyle karşılaştırıldı. Yayın süresine %1 içinde kalan en yüksek korelasyonlu dizi kullanıldı. RoughCut proje içindeki dizi adıdır. [Tüm dizi adayları](sequence_audit.csv)

## Dinleme

[İki pasajı aç](demo/index.html). Ham aralıkların her biri 60 saniyedir. Editör örneği yayından, ürün örneği çalışmanın tam WAV dosyasından kesildi. Tipik pasajın birim başına hata oranı bölüm ortalamasına yakındır. İkinci pasaj editörün koruduğu eşzamanlı konuşma aralığında ürünün yaptığı bir kesimi gösterir.

## Çıktılar

| Kayıt | Ses | Kesimler | Çalışma | Puanlar |
|---|---:|---:|---:|---:|
| MECRA 4 | [WAV](mecra4/kurgu.wav) | [CSV](mecra4/kesimler.csv) | [JSON](mecra4/calisma.json) | [CSV](eval/mecra4/scores_test.csv) |
| POSER 0 | [WAV](poser0/kurgu.wav) | [CSV](poser0/kesimler.csv) | [JSON](poser0/calisma.json) | [CSV](eval/poser0/scores_test.csv) |
| POSER 2+1 bonus | [WAV](poser2bonus/kurgu.wav) | [CSV](poser2bonus/kesimler.csv) | [JSON](poser2bonus/calisma.json) | [CSV](eval/poser2bonus/scores_test.csv) |

[Kullanım](../../docs/URUN.md) · [Ölçümler](summary.csv) · [Duraklamalar](pauses.csv) · [Denetim](validation.json)

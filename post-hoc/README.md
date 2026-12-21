# MECRA 4 · İki mikrofonlu test ve dinleme notları

**Ana sonuç · early tek başına**  ·  Tüm birimlerde 86,35 düzeltme / 10 dk. Bu sonuç iki ayrı mikrofon üzerinden, beş tohumun ortalamasıyla hesaplandı.

Cutback yalnızca rakiptir. `cutback+early` ikincil bir karşılaştırmadır. Ürün tek kanallı sesi doğrudan işler. [Tek kanallı kullanım koşulu ve yeni demolar](../results/deploy/README.md)

Git etiketi `pre-test-freeze` · `dbd2af59f01cb1e67b6176879f28f6949dce1fa5`

Test öncesi dondurulan v1 paketinde early, audio ve text vardı. Ek sistemlerin ayarları test etiketleri açılmadan MECRA 1–3 ile tamamlandı. Late için bölüm dışı tahminler kullanıldı. Ablasyonların C değerleri ve eşikler geliştirme katlarının ortancalarıdır. Dondurma ve test betiklerinin hash kayıtları results/test/opened.json dosyasındadır.

13940 birimden 785 belirsiz birim ve uzun kesimlerdeki 3239 birim dışarıda kaldı. Tüm kümede 9916, Cutback’in bıraktığı kümede 8343 birim var. Payda iki kümede de aynı ham bölüm süresidir.

**Cutback başlangıcının güvenilirliği düşük.** En eski otomatik kayıt kullanıldı. Önceden elle düzenlenmiş olması, başlangıcın hata sayısını olduğundan düşük gösterebilir. Kalan birimlerin seçimi de bu kayda bağlıdır.

## Düzeltme / 10 dk

Her sistem için beş tohumun ortalaması, sabit kurallar için tek sonuç gösterilir. Köşeli parantezler ortak kaynak pencerelerinden hesaplanan %95 güven aralıklarıdır. 180 saniyelik pencereler 2.000 kez örneklendi. Aralıklar bu bölümdeki değişimi ölçer.

| Sistem | Tümü | Kalan |
|---|---:|---:|
| early | 86,35 [71,53 – 99,94] | 19,45 [13,73 – 26,08] |
| audio | 90,06 [76,85 – 102,85] | 28,85 [22,64 – 35,79] |
| text | 179,35 [158,55 – 199,08] | 16,31 [8,50 – 24,60] |
| late | 93,94 [80,33 – 106,69] | 37,76 [30,61 – 45,67] |
| early_no_ssl | 102,49 [87,40 – 116,52] | 34,05 [27,13 – 42,12] |
| early_no_bert | 90,15 [76,71 – 102,87] | 32,24 [25,74 – 39,43] |
| text_lex_only | 179,35 [158,54 – 199,05] | 16,25 [8,44 – 24,58] |
| cutback | 18,03 [9,17 – 27,67] | 16,25 [8,44 – 24,58] |
| rule_dur | 179,35 [158,54 – 199,05] | 16,25 [8,44 – 24,58] |
| rule_filler | 237,42 [211,35 – 261,95] | 103,14 [85,22 – 121,77] |
| cutback+early | 21,24 [14,50 – 29,06] | 19,45 [13,73 – 26,08] |

## F · Tümü / kalan

Metin yoksa early ve late doğrudan ses modelinin kararını kullanır. Metin gerektiren bağımsız sistemler için puan verilmez. Her birimdeki metin, bölüm ve birim türü korunarak 100 kez karıştırıldı. Komut satırı puanlayıcısında ilk karıştırma yer alır. Buradaki ortalama, saklanan 100 karıştırmanın tamamını içerir. Her sistemin ilk karıştırması ve diğer koşulların her tohumu için hata sayıları ve güven aralıkları puanlayıcıyla doğrulandı.

| Sistem | clean | text_missing | text_small_asr | text_plain_whisper | audio_noise_10db | text_shuffled |
|---|---:|---:|---:|---:|---:|---:|
| early | 86,35 / 19,45 | 90,06 / 28,85 | 86,10 / 18,93 | 87,34 / 20,27 | 157,34 / 15,81 | 87,29 / 19,14 |
| audio | 90,06 / 28,85 | 90,06 / 28,85 | 90,06 / 28,85 | 90,06 / 28,85 | 164,65 / 15,85 | 90,06 / 28,85 |
| text | 179,35 / 16,31 | — | 179,96 / 16,88 | 179,35 / 16,25 | 179,35 / 16,31 | 179,42 / 16,34 |
| late | 93,94 / 37,76 | 90,06 / 28,85 | 93,79 / 37,59 | 93,79 / 37,57 | 162,03 / 15,77 | 94,02 / 37,89 |
| early_no_ssl | 102,49 / 34,05 | — | 109,87 / 38,03 | 105,37 / 34,95 | 171,68 / 16,65 | 108,18 / 36,49 |
| early_no_bert | 90,15 / 32,24 | 90,06 / 28,85 | 91,28 / 31,95 | 90,15 / 31,26 | 162,87 / 15,79 | 91,58 / 33,30 |
| text_lex_only | 179,35 / 16,25 | — | 179,35 / 16,25 | 179,35 / 16,25 | 179,35 / 16,25 | 179,35 / 16,25 |
| cutback | 18,03 / 16,25 | 18,03 / 16,25 | 18,03 / 16,25 | 18,03 / 16,25 | 18,03 / 16,25 | 18,03 / 16,25 |
| rule_dur | 179,35 / 16,25 | 179,35 / 16,25 | 179,35 / 16,25 | 179,35 / 16,25 | 179,35 / 16,25 | 179,35 / 16,25 |
| rule_filler | 237,42 / 103,14 | — | 228,51 / 87,84 | 226,94 / 87,21 | 237,42 / 103,14 | 245,65 / 107,93 |
| cutback+early | 21,24 / 19,45 | 30,63 / 28,85 | 20,71 / 18,93 | 22,05 / 20,27 | 17,59 / 15,81 | 20,92 / 19,14 |

## G · Kaynak ölçümü

results/resources.csv çalışma sürelerini, gerçek zaman katsayılarını ve süreç başına tepe RSS değerlerini içerir. Eşzamanlı işler nedeniyle satırlar toplanarak geçen süre bulunamaz. Makine kaydı results/machine.json içindedir. Tarihsel A, B, B2 ve ses çözme kayıtlarında RAM ölçümü yoktu. Ayrı ölçümler post-hoc_preparation_profile satırlarındadır. B2 bellek profili yalnız geliştirme bölümlerini kapsar. Eski B betiğinin durdurma koşulu çalıştı ve ürettiği tablo öncekiyle birebir doğrulandı.

## H · İkincil karşılaştırmanın eski demoları

demo/index.html iki pasajın altı kaydını karşılaştırır. Önceden seçilen 0 numaralı tohum kullanıldı. Tipik örnek, ek kesimlerin net yarar sağladığı yeterli uzunluktaki pencerelerde bölümün birim başına hata oranına yakınlığına göre seçildi. İkinci örnek belirli bir yanlış kesimi gösterir. Pasajların tamamı için ölçüler results/demo_selection.csv içindedir.

İki mikrofonun Premiere klipleri aynı ham aralıklardan yeniden oluşturuldu. Modelin ek kesimleri ilgili mikrofon kanalına uygulandı. Diğer kanalın sesi korunur. Boşta kalan zaman kapatılır. Üç sürümde pasaj başına ortak kazanç ve 8 ms geçiş kullanılır. Müzik ve yayın miksajı dahil değildir.

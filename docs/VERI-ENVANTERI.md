# Veri envanteri: geçmiş podcast kurguları (ilk bakış)

**Tarih:** 19 Aralık 2026 · **Hazırlayan:** Claude · **Yöntem:** `<local>/Documents` klasörü salt okunur erişimle tarandı. Hiçbir dosya değiştirilmedi. Premiere projeleri (`.prproj`, gzip XML) hızlı bir Python betiğiyle okundu. **Aşağıdaki sayılar ilk bakış tahminidir, doğrulanmış ölçüm değildir.**

## 1. Ne var?

| Bölüm | Ham kayıt | Kanal yapısı | Yayımlanan sürüm | Premiere projesi |
|---|---|---|---|---|
| MECRA 1 · Resident Evil | `Eren.wav`, `Semih.wav` ≈ 40,3 dk | **Konuşmacı başına ayrı kayıt**, 48 kHz | ≈ 30,3 dk (`Konuşma.wav`, mp3, mp4) | Var |
| MECRA 2 · Digger | `Eren Digger.wav`, `Semih - Digger.wav` ≈ 52,3 dk | Konuşmacı başına ayrı | ≈ 38,0 dk | Var |
| MECRA 3 · Primetime | `Eren.wav`, `Semih.wav` ≈ 51,3 dk | Konuşmacı başına ayrı | ≈ 26,5 dk | Var |
| MECRA 4 · You Can See Everything | `Eren.wav`, `Semih.wav` ≈ 95,4 dk | Konuşmacı başına ayrı | ≈ 52,0 dk | Var |
| POSER 0 | `ZOOM0665.WAV` ≈ 30,2 dk | Tek kayıt cihazı | Klasörde görülmedi | Var |
| POSER 2+1 bonus | `ZOOM0667.WAV` ≈ 37,9 dk | Tek kayıt cihazı | Klasörde görülmedi | Var |
| POSER 2 | Ham ses klasörde görülmedi (Cutback analiz kopyası ≈ 114 dk) | ? | ? | Var (2 proje) |
| POSER 3 | `Poser 3 Ham Ses.WAV` ≈ 72,2 dk | Tek kayıt cihazı | Henüz kurgulanmadı | Yok. Recut + **Recut Türkçe `words.json`** var |

Toplam ham konuşma: MECRA ≈ 4 saat (iki ayrı mikrofonla), POSER ≈ 2,3 saat (tek cihaz).

## 2. En önemli bulgu: Cutback'in otomatik kurgusu ve Eren'in son kararı aynı projede duruyor

[Cutback](https://intercom.help/cutback-79a5f04f05ec/en/articles/11659231-auto-rough-cut), Premiere içinde sessizlik, dolgu sözcükleri ve tekrar çekimleri otomatik kesen bir eklenti. Her projede:

- Cutback'in ürettiği **"RoughCut"** dizileri (otomatik kararlar), ve
- Eren'in sonradan düzenlediği diziler (örn. `Sequence 01 - RoughCut Copy 01`, `Eren - RoughCut`, `Semih`)

birlikte saklanmış. Her ses klibinin kaynak kayıttaki giriş ve çıkış noktası (Premiere tick, 1 s = 254.016.000.000) okunabiliyor. Bu nedenle, her konuşmacının kaydında hangi aralıkların **(a) Cutback tarafından** ve **(b) Eren'in son kurgusunda** tutulduğu çıkarılabilir.

Bu iki şey sağlar:

1. **Ticari bir rakibin Türkçe çıktısı bedavaya ölçülür.** Ek abonelik veya ses yükleme gerekmez.
2. **Cutback çıktısı ile Eren'in son kurgusu arasındaki fark, editörün otomatik aracı düzelttiği yerlerdir.** Codex planındaki "ikinci kez editör müdahalesi" kavramının gerçek veriden ölçümü budur.

### İlk bakış sayıları (MECRA 2 · Digger, konuşmacı izi başına)

| Dizi | Klip sayısı | Tutulan | Kaldırılan | Kesim uzunluğu dağılımı |
|---|---|---|---|---|
| Cutback RoughCut (iz 1) | 498 | ≈ 39 dk | ≈ 12,6 dk | 112 kesim < 0,3 s, 286 kesim 0,3–0,7 s, 80 kesim 0,7–1,5 s |
| Cutback RoughCut (iz 2) | 654 | ≈ 43 dk | ≈ 8,7 dk | benzer |
| Son kurgu kopyası (iz 1) | 559 | ≈ 20 dk | ≈ 32 dk | kısa kesimler + **27 adet ≥ 10 s içerik kesimi** |
| Son kurgu kopyası (iz 2) | 619 | ≈ 20 dk | ≈ 32 dk | kısa kesimler + 41 adet ≥ 10 s içerik kesimi |

Diğer MECRA bölümlerinde de aynı desen var. Cutback çok sayıda kısa kesim yapıyor. Eren'in son kurgusu bunlara ek olarak uzun içerik kesimleri içeriyor.

## 3. Dikkat edilmesi gerekenler

- **Hangi dizi gerçekten yayımlanan sürüm, henüz kesin değil.** İz başına tutulan süreler, yayımlanan dosya süresiyle doğrudan eşleşmiyor. Bunun nedenleri iç içe diziler, iki konuşmacı izinin farklı kesilmesi veya müzik ve görsel eklemeler olabilir. Doğrulama yolu şudur: son diziyi kaynak zamanlarından yeniden kurmak ve yayımlanan mp3 ile korelasyonla hizalamak. Bu iş Codex'e uygun.
- **≥ 10 s kesimler içerik kararıdır** (konu, uzunluk). Bu projenin kapsamı dışında kalır. Etiket olarak kullanılmamalı, ya maskelenmeli ya da ayrı bir sınıf olarak raporlanmalı.
- **Kısa kesimler karışık:** Sessizlik, nefes, dolgu ve tekrar bu veride ayrı etiketli değil. Yalnızca "tutuldu/kesildi" bilgisi var. Bu nedenle zayıf etiket sayılır. Tür bilgisi, adaylar üzerinden otomatik olarak veya elle örneklenerek eklenmeli.
- **Eren'in son kararları, Cutback'in önerisini görerek verildi.** Bağımsız bir "altın etiket" değil, "Cutback'ten sonra editör kararı" niteliğinde. Raporda bu yanlılık açıkça yazılmalı.
- **Konuşmacı başına ayrı kayıt** eğitimde konuşmacı bilgisi sağlar. Kullanım anında tek karışık kanal varsayılırsa, bu fark yönergenin istediği "eğitim ve kullanım girdi farkı" olarak raporlanmalı.
- **Test ayrımı bölüm düzeyinde yapılmalı.** Örneğin MECRA 1–3 geliştirme, MECRA 4 test olabilir. POSER bölümleri ise tek cihaz kaydı oldukça farklı bir koşul olarak ayrıca test edilebilir.
- Eren'e göre konuşmacıların izni var (proje kullanımı ve herkese açık depoya kısa bir örnek).

## 4. Önerilen sonraki adım (Codex)

1. `.prproj` dosyalarından her dizi ve iz için kaynak aralıklarını `jsonl` olarak çıkaran bir betik yaz (salt okunur, kopya üzerinde).
2. Yayımlanan sürümle eşleşen son diziyi sesle hizalayarak doğrula.
3. Her bölüm için şu üç sınıfı üret: `cutback_cut ∧ final_cut`, `cutback_cut ∧ final_keep` (editör geri aldı), `cutback_keep ∧ final_cut` (editör ek kesti, ≤ 3 s olanlar). Bu üçünün sayısını ve süre dağılımını raporla.
4. Elle etiketlenecek test pencerelerini bu sınıflardan dengeli örnekle.

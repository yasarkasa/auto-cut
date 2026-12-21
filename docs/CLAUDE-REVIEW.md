# CLAUDE-REVIEW · Türkçe podcast otomatik kurgu projesi · Birinci tur

**Tarih:** 17 Aralık 2026 · **İnceleyen:** Claude (Opus 5.5), bağımsız hakem rolünde · **İncelenen belge:** Codex'in `CLAUDE-INCELEME.md` dosyası (araştırma notu, ortak çalışma planı v0.1, 12 sınama örneği) · **Teslim:** 23 Aralık 2026 · **Karar sahibi:** Eren

> Bu dosya tek başına okunabilecek şekilde yazıldı ve Codex'e aynen iletilebilir. Kod yazılmadı, deney yapılmadı. Aşağıdaki hiçbir sayı bu projenin ölçümü değildir. Yayımlanmış skorlar kaynağıyla birlikte verildi. **[Tahmin]** etiketi, doğrulanmamış kendi kestirimlerimi gösterir.

> **Güncelleme (17 Aralık, 10:00).** Hocanın "YZM5110 - Practical Project" PDF'i sonradan okundu. Bölüm 1.1 PDF'e göre doğrulandı. Önceki değerlendirmeyi değiştiren bir şey çıkmadı, aksine §0'daki karar güçlendi.

---

## 0. Karar (tek paragraf)

**Daralt.** Planın en zayıf varsayımı, "ortak denetim" adlı ikinci aşamanın bu derste savunulabilir bir *multimodal learning* katkısı olacağı. Planda bu aşama elle yazılmış kurallardan oluşuyor (komşu kesimleri grupla, kaybolan bilgiyi geri al, boşluğu yerel ritme göre ayarla). Plan, veri seyrek kalırsa öğrenilen birleşimden de vazgeçmeyi öngörüyor (§3 madde 4). Bu durumda teslim edilen şey, iki kipten özellik çıkaran ama hiçbir şeyi öğrenmeyen kural tabanlı bir ses kurgu hattı olur. Multimodal Learning dersinde bu, en çok puan kaybettirecek boşluk. Problem gerçek ve değerli. Ürün kabuğu (tek komut, `kurgu.wav`) bir haftada kurulabilir. Ancak akademik katkı, **metnin tek başına çözemediği Türkçe kurgu kararlarında (vurgulu tekrar ile yeniden çekim, söylem belirleyicisi "yani/şey/işte" ile dolgu) öğrenilen ses+metin birleşiminin katkısını kontrollü biçimde ölçmeye** daraltılmalı. Ortak denetim, ana iddia olmaktan çıkıp bir ablation bileşenine dönüşmeli.

---

## 1. Ödev yönergesi analizi (PDF ile doğrulandı, bkz. §1.1)

| Gereksinim (özetten) | Mevcut planın durumu | Risk |
|---|---|---|
| Gerçek kullanıcı problemi | Güçlü. Eren'in kendi kurgu deneyimi, ölçülebilir zaman maliyeti var. | Düşük |
| En az iki kip | Ses + aynı sesten otomatik döküm. Plan bunu dürüstçe "iki bağımsız sensör değil" diye tanımlıyor. | **Yüksek.** Bkz. §4. Öğrenilen birleşim düşerse multimodality savunusu çöker. |
| Yakın alternatiflerle karşılaştırma | Ürün araştırması geniş. Ürünlerle aynı koşulda ölçüm planı yok, yerine "esinlenen yerel kurallar" var. | Orta. Bu meşru ama raporda açıkça "ürün performansı değil" diye yazılmalı. |
| Açık özgünlük iddiası | "Toplu denetim daha az hatalı müdahale üretir." Dar ve ölçülebilir ama mühendislik iddiası, öğrenme iddiası değil. | **Yüksek** |
| Basit referans | Ham kayıt, sabit eşik var. | Düşük. Ama "güçlü basit yöntem" tanımı eksik (bkz. §6.1). |
| Tek kip kontrolleri | Yalnız ses / yalnız metin var. | **Orta-yüksek.** Metin yolunun zaman damgası yoluyla ses bilgisi sızdırması tanımlanmamış (§4.4). |
| Katkıyı kaldırma deneyi | İki ablation var (anlam kontrolü, toplam ara kontrolü). | Orta. Ablation'lar kural bileşenlerini kaldırıyor, kipleri değil. |
| Bozuk veya eksik girdi | Döküm eksikliği, zaman kayması, karıştırılmış metin, gürültü. | Düşük. İyi tasarlanmış. |
| Kalite, maliyet, hata analizi | Gerçek zaman katsayısı, bellek, P50/P95 var. Hata aşamalara ayrılıyor. | Düşük |
| Sürümü sabit herkese açık depo, küçük örnek, tipik/başarısız demo | Planlı. Paylaşım izni olan ses henüz yok. | **Orta.** İzinli ses yoksa demo yapılamaz. Bugün çözülmeli. |
| AI desteği ve önceki çalışmanın kaydı | Planlı. Eren'in önceki prototipi incelenmedi. | Orta. Prototipten gelen kısımlar ayrılmazsa özgünlük sorusu doğar. |

### 1.1 PDF ile doğrulanan maddeler (proje notun %30'u, bireysel, son gün 23 Aralık)

| PDF'teki ifade (özet) | Bu proje için anlamı |
|---|---|
| §1: Sistem en az iki kip kullanmalı, **birleşimin neye katkı yaptığı değerlendirmeyle gösterilmeli.** | Füzyonun katkısı ölçülmezse temel şart karşılanmaz. §4 ve §8'deki deneyler zorunlu. |
| §2: Dört maddelik novelty statement (çözülmemiş problem, geliştirilecek şey, **multimodal learning neden gerekli**, hangi deney sınayacak) ve karşılaştırma tablosu. "Bir API'nin etrafına arayüz koymak" veya "veri setini değiştirmek" yetmez. | "Türkçe için ilk" veya "onaysız tek komut" iddiası tam olarak bu uyarıya takılır. §3.3'teki dar iddia dört soruya da cevap veriyor. |
| §3: Her kip için veri kaynağı, temsil ve rol. **Hangi parçaların öğrendiği** açıkça gösterilmeli. Eğitim ile kullanım anındaki girdi farkı yazılmalı. Önce basit baseline. Küçük model, dondurulmuş kodlayıcı ve sınırlı uyarlama yeterli. | Öğrenilen füzyonun zorunlu olması gerektiği yorumunu doğruluyor. Eğitimde insan etiketi ve kontrollü minimal çiftler var, kullanımda yalnız ses + otomatik döküm var. Bu fark raporda yazılmalı. |
| §4: Basit referans, uygun tek kipli alternatifler, **katkının ablation'ı**, eksik/bozuk/**çelişen** girdi, kalite ve kaynak ölçümü, hata analizi. "Eksik sensör ile gürültülü sensör farklı tepki gerektirebilir." Rastgelelik varsa deneyler tekrarlanmalı. Olumsuz sonuç açıkça yazılabilir. | Eksik döküm (ASR başarısız) ile gürültülü döküm (küçük ASR, yapay hata) ayrı koşullar olmalı. **Çelişen girdi** maddesine §8'deki metin karıştırma deneyi doğrudan cevap veriyor. Tohumlar ve tekrarlar (LORO CV, bootstrap, karıştırma) raporlanmalı. |
| §5: `<Soyad>_YZM5110_Practical.pdf`, ilk sayfada depo adresi, sayfa sınırı yok. Herkese açık depo, sabitlenmiş commit/tag, bağımlılık sürümleri, veri erişim talimatı, komutlar, konfigürasyonlar, tohumlar, kayıtlı sonuçlar, tablo ve şekil scriptleri, küçük çalışan örnek, dış servis bağımlılıkları ve tekrar üretilebilirlik sınırları. | Paylaşım izni olan kısa ses örneği şart. Dış servis kullanılırsa (Gemini, Cleanvoice) tekrar üretilebilirlik sınırı yazılmalı. Yerel model tercihi bu yüzden de doğru. |
| §5 Demo: tipik örnek + başarısız veya bozuk girdili örnek, her kipin rolünü açıklayan, canlı kurulum güvenilmezse kayıt yedeği. | Durum A (vurgulu tekrar) iyi bir başarı demosu, Durum C (konuşmacılar arası yankı) veya küçük ASR koşulu iyi bir başarısızlık demosu olabilir. |

**Not kaybettirebilecek noktalar, önem sırasıyla:**

1. **Öğrenilen bir birleşim bileşeninin olmaması.** Plan bu olasılığı açıkça bırakıyor. Kesin olarak kapatılmalı: en az bir öğrenilen füzyon modeli, iki tek kipli model ile aynı veri üzerinde.
2. **Novelty'nin ürünlerle çakışması.** Tek komutla otomatik temizlik (Cleanvoice, Audo), Türkçe otomatik kurgu (Pixel+, DiloCut), metinden kurgu kararı (DiloCut, TalkLess, RoughCut-Bench) zaten var. "Otomatik", "Türkçe" ve "anlamı koruyan" kelimeleri tek başına katkı sayılmaz.
3. **Küçük ve tek etiketçili değerlendirme.** Eren hem geliştirici hem tek etiketçi. Birkaç kayıtla istatistiksel iddia zayıf kalır.
4. **Ana metriğin ana katkıyı ölçmemesi.** Ortak denetim çoğunlukla *birleşim noktasının duyulma kalitesini* değiştirir. Olay düzeyinde "hatalı müdahale/10 dk" bunu iyi yakalamaz (bkz. §6.3).

---

## 2. Kaynak denetimi

### 2.1 Codex'in iddialarını kontrol ettiğim kaynaklar

| Kaynak | Codex'in ifadesi | Benim kontrolüm | Düzeltilmiş ifade |
|---|---|---|---|
| [Audo · Remove retakes](https://audo.ai/remove-retakes) | "Türkçe … yedi yeniden başlama komutu dili arasında yok. Genel ses ve tekrar desteği yine bulunabilir." | Sayfa, **tekrar eden cümle eşlemesinin 65 dökümleme dilinin tamamında, Türkçe dahil** çalıştığını açıkça yazıyor. Yalnız "baştan alayım" gibi sözlü sıfırlama komutları 7 dille sınırlı. Kural: 30 s içinde, aynı başlangıçtan sıralı en az %60 sözcük eşleşmesi, son çekim tutulur, 3 sözcük ve altı cümleler istisna. | **"Audo'nun cümle tekrarı eşlemesi belgeye göre Türkçeyi kapsıyor. Türkçe çekim komutları ve Türkçeye özel dolgu listesi belgelenmemiş."** Bu, Audo'yu Codex'in yazdığından daha yakın bir rakip yapar. |
| [Audo · Remove filler words](https://audo.ai/remove-filler-words) | 8 özel dolgu dili, Türkçe yok. | Doğru. Listede olmayan dillerde yalnız "uh/hmm" benzeri sesler ve tekrarlanan sözcükler aranıyor. Kesimler otomatik, metin editöründe geri alınabiliyor. Uzun duraklamalar varsayılan olarak kısaltılmıyor. | Doğru |
| [Cleanvoice · dil tablosu](https://docs.cleanvoice.ai/docs/v2/rest/languages), [yapılandırma](https://docs.cleanvoice.ai/docs/v2/rest/configuration) | Türkçe dolgu algılama, nefes, uzun boşluk, kekemelik ayarlanabiliyor. | Doğru. Türkçe dolgu tablosunda listeli. En doğru modeller İngilizce, Almanca, Rumence için belirtiliyor. API düzenlenmiş ses veya `export_timestamps` ile kesim listesi dönebiliyor. `muted` seçeneği kesmek yerine susturuyor. | Doğru. Ek: **Cleanvoice kesim listesi verebildiği için olay düzeyinde puanlanabilir bir karşılaştırma mümkün**, eğer Eren izinli bir sesi yüklemeyi kabul ederse. |
| [Pixel+ · Otomatik kurgu](https://pixelplusapp.com/tr/auto-cut) | Türkçe, en fazla 15 dk, 2 GB, MP4/MOV/WebM, çıktı MP4. | Doğru. Ek olarak her cümlenin en iyi çekimini tutuyor, öksürük, gülme, ara sözleri de çıkarıyor. Tempo seçenekleri (Natural/Tight/Fast) ve sözcük düzeyinde geri alma var. Analiz için yalnız ses yükleniyor. | Doğru |
| [DiloCut](https://github.com/kvrios/dilocut-semantic) (README'yi ham GitHub üzerinden okudum) | Metin tabanlı karar, ses yalnız kesim kenarı için, tonlamayı duymaz, çok konuşmacı hedef dışı. | Doğru. Ek bulgular: (a) Varsayılan karar modeli **Claude** (Claude Code üzerinden), (b) Türkçe Gemini dökümüyle **canlı test edilmiş**, (c) kısa video/reels için tasarlanmış, çıktı render değil NLE zaman çizelgesi, (d) **yol haritasında "sesten okuma kalitesi sinyalleri (hız, enerji…)" var.** | DiloCut, "sesin hangi çekimin kalacağına katkısı" fikrini açıkça yol haritasına almış. **Özgünlük penceremiz dar ve zamanla kapanıyor.** Bunu raporda dürüstçe yazmak, saklamaktan daha güçlü. |
| [Descript · Edit for Clarity](https://www.descript.com/ai/edit-for-clarity) | Tek tıkla dolgu, dağınık anlatım, boşluk temizliği. | Sayfa uzun sapmaları ve "meandering" anlatımı hedef olarak sayıyor. Dil desteği ve önizleme zorunluluğu sayfada yok. Tekrar çekim ayrı bir araç. | Doğru, dil desteği belirsiz |
| [Zhu, Caceres, Salamon, Interspeech 2022](https://www.isca-archive.org/interspeech_2022/zhu22e_interspeech.pdf) | AVC-FillerNet olay F1 %92,8, VC-FillerNet %71,0, 200 ms tolerans. | Sayılar doğru. **Codex'in atladığı kritik ayrıntı:** sistem, ASR'nin dolguları *yazmamasını* bir sinyal olarak kullanıyor. VAD konuşma görüp ASR sözcük üretmiyorsa orası dolgu adayı. | Bu, "metin kipi" ile "zaman bilgisi" arasındaki sızıntı tartışmasının merkezinde (bkz. §4.4). |
| [Ferreira vd., DiSS 2025](https://www.isca-archive.org/diss_2025/ferreira25_diss.pdf) | wav2vec2 0,691; +Whisper 0,702; +CrisperWhisper 0,668. | Sayılar doğru. | Füzyonun kazancı küçük ve kararsız. **Bu projede de metnin katkısı sıfır çıkabilir.** Planın bunu başarısızlık değil sonuç olarak raporlaması gerekir. |
| [Teleki vd., arXiv 2509.20321](https://arxiv.org/abs/2509.20321) | Akıl yürütme modelleri akıcı içeriği de siliyor. | Doğru. Güncel başlık: *Conversational Speech Reveals Structural Robustness Failures in SpeechLLM Backbones* (v2, Mart 2026). | Doğru. LLM'i karar verici yapmama gerekçesi olarak geçerli. |
| [Basis Conversations 1500](https://huggingface.co/datasets/basis-ai/basis-conversations-1500) | "Olay etiketleri editör tercihleri değil." | Doğru ama eksik. Veri kartı **self-repair** olayı için `filler, repeat, self-correction, restart, abandoned` etiketleri ve insan tarafından yargılanmış anları listeliyor. Türkçe 19,6 saat, 27 konuşma, 40 konuşmacı, 3,2 saat insan etiketli. Kişi başına ayrı 48 kHz kanal. Erişim insan onaylı, lisans özel. | **Türkçe aday tespiti için dışarıdan bağımsız bir test seti olabilir.** Onay süresi belirsiz olduğu için bugün başvurulmalı, 19 Aralık'a kadar gelmezse plandan çıkarılmalı. |

**Kendim yeniden doğrulamadıklarım:** Riverside, Auphonic, Makas, Gling, Resound, TranscriptCut, Video Processing Tool, Das 2018, Nishizaki 2007, Morrison 2021, FluentSpeech, Shen 2023 (başlık ve görev tanımı dışında), Reddy 2021, Erdoğan 2013, Yılmaz 2004, tr-podcast-dataset, Wren, Respiro. Bunlar Codex'in özetiyle duruyor. Raporda kullanılacaksa Eren'in kendisi açıp kontrol etmeli.

### 2.2 Codex'in gözden kaçırdığı daha yakın çalışmalar

| Çalışma | Ne yapıyor | Neyi geçersiz kılıyor veya değiştiriyor |
|---|---|---|
| [TalkLess, Benharrak, Peng, Pavel, UIST 2025](https://arxiv.org/abs/2507.15202) | Podcast, röportaj, ders konuşmalarını GPT-4o adayları + puanlama ile kısaltıyor, VoiceCraft ile kaynak sesi düzenliyor. Dolgu, tekrar, yeniden başlatma temizleniyor. 12 kişilik kullanıcı çalışması. | "Anlamı koruyarak otomatik kısaltma" fikri İngilizcede yayımlanmış ve kullanıcı çalışmasıyla değerlendirilmiş. **Bizim katkı iddiamız bunu kapsamamalı.** Değerlendirme tasarımı (kapsam, tutarlılık hatası sayımı) iyi bir referans. |
| [RoughCut-Bench, Zhao vd., arXiv 2611.24098](https://arxiv.org/pdf/2611.24098) | Konuşma ayarında dolgu kaldırma, ifade tekrarı temizleme (RM→R) ve düşük değerli kısımları kırpma için benchmark. **Yalnız ASR dökümü kullanıyor ve prozodiyi kullanmadığını açıkça sınırlılık olarak yazıyor.** | Hem rakip hem de **bizim için en iyi gerekçe kaynağı**. "Metin tabanlı sistemlerin yazarları prozodi eksikliğini sınırlılık olarak kabul ediyor" cümlesi literatüre dayanarak kurulabilir. RM→R çift başarı oranı metriği, tekrar çiftleri için doğrudan kullanılabilir. |
| [Romana, Koishida, Mower Provost, arXiv 2311.00867](https://arxiv.org/abs/2311.00867) | ASR dökümüne dayanan akıcısızlık tespitinin dökümün akıcısızlıkları ne kadar doğru yazdığına bağlı olduğunu, doğrudan sesten çalışan yöntemin daha iyi olduğunu, multimodal mimarilerin tek kipli yöntemleri geçtiğini bildiriyor. | Multimodality gerekçesi için güçlü kaynak. Ama aynı zamanda uyarı: **zayıf Türkçe ASR'de metin kipi zarar verebilir.** |
| [StuD, Khanna vd., IJCNLP-AACL 2025](https://preview.aclanthology.org/ingest-ijcnlp-aacl/2025.ijcnlp-long.39.pdf) | wav2vec2/HuBERT + Whisper dökümü (Llama-2 ile kodlanmış) füzyonu. Tablo 1'de akustik ortalama 0,60, metin eklenince 0,82. Metin tek başına akustikten zayıf. | Ses+döküm füzyonunun anlamlı kazanç verebildiği yayımlanmış bir örnek. Ferreira 2025 ile birlikte verilirse literatürün **karışık** olduğu dürüstçe gösterilir. (Not: makalenin ablation metnindeki satır adları tabloyla tam örtüşmüyor.) |
| [Plauché ve Shriberg, ICPhS 1999](https://www.sri.com/publication/speech-natural-language-pubs/data-driven-subclassification-of-disfluent-repetitions-based-on-prosodic-features/) | Tekrarların prozodik özelliklerle üç alt gruba ayrıldığını gösteriyor. | "Aynı sözcüklerden oluşan iki tekrarı prozodi ayırabilir" hipotezinin klasik dayanağı. |
| [CrisperWhisper](https://huggingface.co/nyrahealth/CrisperWhisper) ([makale](https://arxiv.org/abs/2408.16589)) | Model kartı, orijinal Whisper'ın akıcısızlıkları atlama eğiliminde olduğunu belirtiyor. Kendisi yalnız İngilizce ve Almanca, CC-BY-NC. | **Türkçede faster-whisper "eee"leri büyük olasılıkla yazmayacak veya tutarsız yazacak [Tahmin].** Bu hem metin yolunu zayıflatır hem de sızıntı kanalı yaratır. Pilotta ilk ölçülecek şey bu. |
| [MFA Türkçe akustik model](https://mfa-models.readthedocs.io/en/latest/acoustic/Turkish/Turkish%20CV%20acoustic%20model%20v2_0_0.html) | Montreal Forced Aligner için Common Voice Türkçe akustik modeli ve sözlük. | Whisper'ın çapraz dikkat tabanlı sözcük zamanları yüzlerce ms kayabilir [Tahmin]. Kesim sınırları için zorla hizalama yedek yol olarak değerlendirilmeli. Ancak MFA'nın dolgu ve kısaltılmış Türkçe sözlerdeki başarımı bilinmiyor. |
| [Baltrušaitis vd., 2017](https://arxiv.org/abs/1705.09406) ve [Liang, Zadeh, Morency, 2022](https://arxiv.org/abs/2209.03430) | Multimodal ML'nin temel taksonomisi. Liang vd. kipleri heterojenlik yelpazesinde ve redundancy/uniqueness/synergy etkileşimleriyle tanımlıyor. | Ders açısından multimodality savunmasının çerçevesi bunlarla kurulmalı (bkz. §4). |

---

## 3. Özgünlük analizi

### 3.1 Eren'in problemi mevcut çözümler karşısında nerede?

| Eren'in istediği | Mevcut durum | Kalan boşluk |
|---|---|---|
| Tek komut, onaysız, bitmiş ses dosyası | Cleanvoice API zaten bunu yapıyor. Audo/Descript tek tıklık. | Yok. **Katkı olamaz.** |
| Türkçe dolgu, nefes, sessizlik | Cleanvoice (Türkçe listeli), Pixel+ (Türkçe), Auphonic (dilden bağımsız sessizlik/nefes) | Türkçe *doğruluğu* yayımlanmamış. Ölçmek bir değerlendirme katkısıdır, yöntem katkısı değildir. |
| Tekrar cümlelerden doğrusunu seçmek | Audo (Türkçe dahil, son çekimi tut kuralı), Pixel+ ("en iyi çekim"), DiloCut (LLM, gerekçeli) | **Metin özdeş veya çok benzer olduğunda hangisinin tutulacağını sesin belirlemesi.** Audo kuralı sıradan, DiloCut metinden karar veriyor ve tonu duymadığını yazıyor, RoughCut-Bench prozodiyi kullanmıyor. **En savunulabilir boşluk bu.** |
| "yani / şey / işte" gibi çok işlevli Türkçe söylem belirleyicilerini doğru ayırmak | Ürünlerin hiçbiri bunun Türkçe doğruluğunu belgelemiyor. | İkinci savunulabilir boşluk. Türkçeye özgü ve dilbilim kaynağıyla desteklenebiliyor (Erdoğan 2013, Yılmaz 2004, doğrulanmadı). |
| Kesimlerin üst üste binerek doğal olmayan boşluk yaratmaması (ortak denetim) | Ürünlerin iç işleyişi belgelenmemiş. Audo "doğal duraklamayı koruyor" diyor. | Mühendislik açısından değerli. **Akademik katkı olarak zayıf** çünkü (a) kural tabanlı, (b) ürünlerin bunu yapıp yapmadığını bilemeyiz, (c) etkisi dinleme testinde görünür, olay metriğinde değil. |
| Konu sapmalarını çıkarmak | Descript, Audo, DiloCut, TalkLess vaat ediyor. | Bir haftada savunulamaz. Codex'in kapsam dışı bırakma kararı doğru. |

### 3.2 İddiaların sınıflandırması

**Savunulabilir (ölçülürse):**
- "Metni özdeş veya neredeyse özdeş aday çiftlerinde (vurgulu tekrar ile hatalı çekim) yalnız döküm kullanan bir karar mekanizması şans düzeyine iner. Prozodik özellikler ekleyen öğrenilmiş füzyon bu kümede anlamlı kazanç sağlar." Bu yanlışlanabilir, dar ve ders konusuyla doğrudan ilgili.
- "Türkçe söylem belirleyicilerinde (yani, şey, işte) sözcük listesiyle silme, korunması gereken kullanımları X oranında bozar. Bağlam metni + akustik tereddüt füzyonu bunu Y'ye indirir."
- "Türkçe podcast konuşmasında kullanılabilir, editör eylemi etiketli küçük bir değerlendirme seti ve protokolü." (Değerlendirme katkısı. Ses paylaşım izni yoksa yalnız protokol ve etiket şeması paylaşılır.)

**Zayıf veya savunulamaz:**
- "İlk Türkçe otomatik podcast kurgu sistemi." Yanlış (Pixel+, DiloCut, Cleanvoice).
- "Kullanıcı müdahalesi gerektirmeyen" iddiası bir katkı değil, bir ürün ayarı.
- "Toplu denetim daha az hatalı müdahale üretir." Ölçülebilir ama ders açısından öğrenme içermiyor ve büyük olasılıkla "daha az keserek iyi görünme" ile karışır (§6.2).
- "Anlam korunuyor" demek, anlam kaybını sayan bir metrik ve ikinci bir dinleyici olmadan desteklenemez.

### 3.3 Yaklaşımı güçlendirme önerim

Ürün hattını koru, ama araştırma sorusunu tek bir öğrenilebilir karara indir:

> **Araştırma sorusu.** Türkçe sohbet kayıtlarında, otomatik üretilmiş kesim adayları için *kes / tut / kısalt* kararını veren bir sınıflandırıcıda, ses temsillerinin dökümden elde edilen bağlamsal dil temsillerine eklediği bilgi nedir ve bu bilgi hangi olay türlerinde yoğunlaşır?

Bu soru üç şeyi birden çözer: (1) öğrenilen bir füzyon zorunlu hâle gelir, (2) tek kip ve ablation deneyleri doğal olarak tanımlanır, (3) Eren'in ürünü bu sınıflandırıcıyı kullanan bir uygulama olarak demo edilir. Ortak denetim, üründe kalır ve bir ablation olarak raporlanır.

---

## 4. Multimodal learning analizi

### 4.1 Ses + aynı sesten otomatik döküm, bu ders için yeterli mi?

**Kısa cevap:** Kendi başına sınırda. Öğrenilen füzyon ve kip katkısını gösteren kontrollü deneylerle savunulabilir, onlarsız savunulamaz.

**Lehte argümanlar (literatür):**
- Multimodal duygu analizi literatürünün temel veri setlerinde (örn. CMU-MOSI/MOSEI) "dil" kipi, aynı kişinin konuşmasının dökümüdür. Ses ve konuşma dili bu literatürde rutin olarak ayrı kipler sayılıyor.
- Liang vd. (2022) kipleri ikili bir ayrım yerine **heterojenlik yelpazesinde** tanımlıyor: temsil yapısı, ayrıklık/süreklilik, gürültü yapısı, bilgi türü. Sürekli akustik sinyal ile ayrık sözcük dizisi bu boyutların çoğunda farklı.
- Romana vd. ve StuD, ses+döküm füzyonunun akıcısızlık tespitinde tek kipleri geçebildiğini bildiriyor.

**Hocanın yapabileceği itirazlar (ve ciddiye alınması gerekenler):**
1. **"Döküm yeni bilgi taşımaz."** ASR sesin deterministik bir fonksiyonu. Veri işleme eşitsizliği gereği döküm, sesin içermediği bilgiyi içeremez. Bu itiraz teknik olarak doğru. **Doğru cevap:** metnin katkısı yeni gözlem değil, *dış metin korpuslarından öğrenilmiş dil bilgisinin* (ASR dil modeli, BERTurk gibi kodlayıcı) karar mekanizmasına aktarılmasıdır. Rapor bunu açıkça böyle tanımlamalı: "aynı sinyalin, farklı ön bilgiyle eğitilmiş iki heterojen görünümü". Codex planı bu dürüstlüğe sahip ("iki bağımsız sensör iddiası yok"). Bu iyi ve korunmalı.
2. **"Füzyon yoksa multimodal learning yok."** Planda öğrenilen birleşim isteğe bağlı. Kesinleştirilmeli.
3. **"Metin, zaman damgalarıyla zaten akustik bilgiyi taşıyor."** Sözcük süreleri, aralar ve ASR'nin yazmadığı bölgeler akustik bilgidir (Zhu 2022 bunu bilerek kullanıyor). Metin yolu bunlarla beslenirse "metin kipi" ölçümü kirlenir. Bkz. §4.4.
4. **"Kural tabanlı ortak denetim neden bir öğrenme katkısı?"** Değil. Bunu ana katkı olarak sunmak, dersin konusundan uzaklaşmak olarak okunabilir.

### 4.2 İki kipin tamamlayıcı olduğunu nasıl kanıtlarız?

Tek bir F1 artışı yetmez. Aşağıdaki dört kanıtın en az üçü raporda olmalı:

1. **Aynı aday kümesi üzerinde unimodal vs füzyon** (sabit adaylar, sabit etiketler, aynı model ailesi, aynı eğitim protokolü). Kazanç, kayıt bazında kümelenmiş bootstrap güven aralığıyla verilir.
2. **Olay türüne göre ayrıştırma.** Beklenti: dolgu/nefes/sessizlikte ses baskın, söylem belirleyicilerinde metin baskın, özdeş tekrar çiftlerinde ses gerekli. Bu desen görülürse tamamlayıcılık için güçlü kanıt olur. Görülmezse bu da raporlanır.
3. **Hata örtüşmesi analizi.** Ses-yalnız ve metin-yalnız modellerin *farklı* örneklerde hata yaptığını gösteren 2×2 tablo. "Biri doğru, diğeri yanlış" hücreleri büyükse ve füzyon bunları kurtarıyorsa tamamlayıcılık var. Kâhin birleşim (oracle) üst sınırı da verilir.
4. **Kontrollü minimal çift seti** (Codex'in "En öğretici kontrol" önerisinin genişletilmiş hâli). Aynı metin, farklı niyet. Metin-yalnız model burada yapısal olarak şans düzeyindedir. Ses veya füzyon şansı geçerse, sesin özgün (unique) bilgi taşıdığı gösterilir.

### 4.3 Füzyon mekanizması yeterli mi? Ne öğrenilebilir olmalı?

Planda önerilen "her özellik grubu için düzenlileştirilmiş lojistik regresyon" **elle seçilmiş özelliklerle** sınırlı kalırsa ders için zayıf, ama veri miktarı göz önüne alınınca yanlış bir seçim de değil. Önerim:

| Bileşen | Öğrenilebilir mi? | Öneri |
|---|---|---|
| ASR (faster-whisper) | Dondurulmuş | Doğru. İnce ayar bir haftada riskli. |
| Ses temsili | Dondurulmuş ön-eğitimli kodlayıcı + öğrenilen projeksiyon | Aday penceresi ve ±1 s bağlam için çok dilli SSL kodlayıcı (örn. XLS-R tabanlı wav2vec2 veya Whisper kodlayıcı katmanları) ortalama havuzlama + eldeki prozodik özellikler (perde eğimi, enerji, süre, konuşma hızı). Hangi kodlayıcının Türkçede daha iyi olduğu pilotta denenmeli. |
| Metin temsili | Dondurulmuş Türkçe kodlayıcı + öğrenilen projeksiyon | Aday sözcük(ler) ve ±N sözcük bağlam için Türkçe BERT türü kodlayıcı. Eşleşen tekrar çiftleri için sıralı sözcük benzerliği, sayı/olumsuzluk/ek farkı gibi açık özellikler. |
| **Füzyon** | **Öğrenilen, zorunlu** | En az iki varyant: (a) erken füzyon: birleştirilmiş vektör üzerinde L2 lojistik regresyon veya tek gizli katmanlı küçük MLP, (b) geç füzyon: tek kipli olasılıkların öğrenilen ağırlıklarla birleşimi. Az veriyle karmaşık çapraz dikkat **önerilmez**. Aşırı öğrenir ve ablation'ı yorumsuz bırakır. |
| Kesim kararı eşiği | Geliştirme setinde ayarlanır, sonra dondurulur | Doğru. |
| Sessizlik hedef uzunluğu | Konuşmacının kendi dağılımından tahmin | Bu "öğrenme" değil istatistiksel kestirim olarak yazılmalı. |
| Ortak denetim | Kural tabanlı kalabilir | Ablation olarak raporlanır, katkı olarak değil. |

Eğitim protokolü: **kayıt bazında birini dışarıda bırak (leave-one-recording-out) çapraz doğrulama** geliştirme setinde, test seti tamamen ayrı ve bir kez açılır.

### 4.4 Zaman damgası ve aday seçimi kaynaklı bilgi sızıntısı

Bu, planın en az işlenmiş teknik riski. Üç kanal var:

1. **Zaman damgası kanalı.** Metin yoluna sözcük süreleri, sözcükler arası boşluklar veya "ASR'nin bir şey yazmadığı bölge" bilgisi giderse, metin modeli fiilen akustik süre bilgisi kullanır. **Kural:** metin-yalnız özellik vektöründe hiçbir zaman, süre veya boşluk alanı olmamalı. Zaman yalnızca adayı ses dosyasına geri eşlemek için kullanılır. Bu bir birim testiyle zorlanmalı (özellik şemasında `time`, `dur`, `gap`, `ms` içeren alan varsa test başarısız olur).
2. **Aday üretimi kanalı.** Adaylar ses ve metin dedektörlerinin birleşiminden geliyorsa, sabit aday kümesi üzerinde değerlendirilen "metin-yalnız" sınıflandırıcı, ses dedektörünün bulduğu adayları da görür. Yani adayın *var olması* sesten gelen bilgidir. **Kural:** her aday kaydına `candidate_source ∈ {audio, text, both}` yaz. İki analizi ayrı raporla: (a) uçtan uca, her sistem kendi adaylarını üretir, (b) sabit havuz, yalnız karar aşaması karşılaştırılır. (b) sonuçlarını tek kip sonucu diye sunma (Codex bunu doğru belirtmiş).
3. **ASR ihmali kanalı.** Whisper'ın dolguları yazmama eğilimi, "burada döküm boş" bilgisini akustik bir sinyale çevirir. Codex'in tasarımında metin yolunun "dökümdeki tereddütler" özelliği, ASR tutarsız yazıyorsa çok az bilgi taşır, tutarlı atlıyorsa bilgiyi zaman boşluğuna taşır. Pilotta 60–90 saniyede şu sayılmalı: gerçek "eee"lerin kaçı dökümde yazılı, kaçı atlanmış, kaçı başka sözcüğe dönüşmüş.

**Sızıntıyı yakalama testleri:**
- *Zaman-yalnız kontrol:* sözcükleri `<w>` yer tutucusuyla değiştirip yalnız zaman damgalarını bırakan bir model. Bu model metin-yalnız modele yakın başarı gösteriyorsa metnin katkısı sözcük içeriğinden değil zamandan geliyor demektir.
- *Sözcük kimliği kontrolü:* yalnız aday sözcüğün kendisini (örn. "yani") gören, bağlamı görmeyen bir model. Metin-yalnız model bunu geçemiyorsa "bağlam anlayışı" iddiası kurulamaz.

---

## 5. Teknik mimari analizi

### 5.1 Model ve algoritmalar

- **ASR seçimi.** faster-whisper makul ve yerel. Ancak (a) Türkçe dolgu yazımı tutarsız olacak [Tahmin], (b) sözcük zamanları çapraz dikkat tabanlı DTW ile hesaplanır ve kesim sınırı için kaba olabilir [Tahmin]. Öneri: kesim sınırlarını sözcük zamanından değil, sözcük zamanı ±150 ms çevresinde düşük enerji arayarak belirle (planın §3.6'sı bunu söylüyor, doğru). Model boyutu: önce `small` ve `medium` ile 90 s'de WER'i elle kontrol et, `large-v3` yalnız gerekiyorsa. Türkçe WER'i yayımlanmış rakamlardan değil, Eren'in kendi pilot kaydından ölç.
- **Akustik yol.** Planın enerji/ötümlülük/perde/spektral düzlük önerisi doğru ama tek başına zayıf bir baseline'dır (Zhu vd. 2023'ün işaret ettiği gibi). Ön-eğitimli SSL temsilleri eklenmeli.
- **Metin yolu.** "Yakın cümlelerin sıralı sözcük benzerliği" Audo kuralının yerel karşılığı. İyi bir özellik. "Yarın gelirim / yarın gelmem" ek farkı için karakter düzeyinde veya morfolojik fark özelliği (Türkçe için kritik) eklenmeli.
- **LLM kullanımı.** Planda yok. **Katılıyorum.** DiloCut ve TalkLess bu alanı kaplıyor, Teleki vd. aşırı silme gösteriyor, maliyet ve gizlilik riski var.
- **Gereksiz karmaşıklık.** Parçalı işleme ve sınır tekilleştirme (§3.1), Wren/Respiro bağımlılıkları, PodcastFillers'ın tamamını indirmek bu hafta gereksiz. 30 dakikalık ses tek parça olarak RAM'e sığar (16 kHz mono float32 yaklaşık 115 MB).

### 5.2 Veri setleri ve lisanslar

| Veri | Kullanım | Lisans/erişim | Karar |
|---|---|---|---|
| Eren'in izinli kayıtları | Ana geliştirme + test | Konuşmacıların açık izni gerekli. Herkese açık depoya yalnız paylaşım izni olan kısa örnek girer. | **Zorunlu.** Bugün kaç dakika olduğu netleşmeli. |
| Eren'in kontrollü minimal çift kayıtları | Kip katkısı probu | Eren'in kendi sesi, sorunsuz | **Şiddetle öneriliyor.** 1–2 saatlik kayıt işi, en yüksek akademik getirili veri. |
| Basis Conversations 1500 (Türkçe) | Dış Türkçe tespit testi | İnsan onaylı erişim, özel lisans, yeniden dağıtım yok | Bugün başvur. Gecikirse bırak. |
| PodcastFillers | İsteğe bağlı İngilizce ön-eğitim | Ticari olmayan kullanım | Bu hafta gereksiz. |
| tr-podcast-dataset | Kısa parça | Doğrulanmadı | Kaynak izinleri belirsizse kullanma. |

### 5.3 Donanım, süre ve maliyet [Tahmin, ölçülmedi]

- Eren'in makinesi bir Mac (Finder ekran görüntüsünden). Apple Silicon olduğu varsayılırsa: faster-whisper CPU int8 `small` modeli 30 dk ses için birkaç dakika, `large-v3` için onlarca dakika sürebilir. Metal hızlandırmalı alternatifler (whisper.cpp, mlx-whisper) daha hızlı olabilir ama ikinci bir ASR yolu eklemek bu hafta riskli. **Pilotta gerçek zaman katsayısı ölçülsün, sonra karar verilsin.**
- SSL kodlayıcı ile yalnız aday pencerelerinin gömülmesi (birkaç yüz aday) CPU'da dakikalar mertebesinde olmalı.
- Lojistik regresyon / küçük MLP eğitimi saniyeler.
- Para maliyeti: yerel çalışılırsa sıfır. Ticari ürün karşılaştırması yapılırsa abonelik/kredi maliyeti ve ses paylaşım izni gerekir.

### 5.4 Bir haftada uygulanabilirlik

| Parça | Gerçekçilik |
|---|---|
| Uçtan uca hat (çöz → ASR → aday → karar → render) | Gerçekçi (Codex) |
| Ses ve metin gömme + üç sınıflandırıcı + LORO CV | Gerçekçi, eğer etiketli adaylar 18–19 Aralık'ta hazırsa |
| Ortak denetim (tüm kurallar) | Kısmen. Yalnız "toplam boşluk" kuralı yapılsın, "anlam kaybını geri al" kuralı en riskli ve ertelenebilir. |
| Bağımsız puanlayıcı | Gerçekçi (Claude) |
| 3+ bağımsız test kaydı etiketleme | **Darboğaz.** Etiketleme hızı yaklaşık 1 dk ses için 5–10 dk iş [Tahmin]. 30 dk etiketli ses Eren'in 3–5 saatini alır. |
| İkinci etiketçi | Belirsiz. Bulunamazsa "tek etiketçi" sınırlılığı yazılır. |
| Kör dinleme testi | Küçük ölçekte (3–5 dinleyici, 6–10 pasaj) gerçekçi. |
| Ticari ürün testi | İsteğe bağlı. İzin ve zaman varsa yalnız Cleanvoice (API + kesim listesi). |

---

## 6. Deneysel tasarım eleştirisi

### 6.1 Baseline'lar ve en güçlü basit yöntemin adil tarifi

Codex'in listesi iyi bir iskelet. Eksik olan, **gerçekten güçlü** bir basit referansın açık tanımı. Önerim "Kural-Güçlü" (Rule-Strong) baseline'ı:

1. **Sessizlik:** konuşmacının kendi duraklama dağılımının (örn. medyan ve 75. yüzdelik) üstündeki duraklamaları bu değere kısalt. Sabit eşik değil, kayda uyarlanmış.
2. **Dolgu sesi:** VAD konuşma var + ASR sözcük yok + düşük spektral değişim + ötümlü ve uzamış ünlü koşulu (AVC-FillerNet'in sezgisel karşılığı).
3. **Sözcüksel dolgu:** "yani/şey/işte/hani/eee" sözcüğü, **iki yanında da en az X ms duraklama varsa** kes. Yalnız sözcük listesi değil, duraklama ile sınırlandırılmış liste. Bu, gerçekçi ve sanıldığından güçlü bir kuraldır.
4. **Tekrar:** Audo kuralı: 30 s, aynı başlangıç, sıralı ≥%60 sözcük eşleşmesi, sonuncuyu tut, ≤3 sözcük istisna.
5. **Nefes:** izole, ötümsüz, belirli süre aralığında, sözcükle örtüşmeyen bölgeleri azalt (kesme yok).
6. Aynı render motoru ve geçişler.
7. Tüm eşikler **yalnız geliştirme setinde** ayarlanır.

Bu baseline zaten iki kipi kullanıyor. Bu yüzden ana karşılaştırma "öğrenilen füzyon vs Kural-Güçlü" olmalı. Öğrenilen füzyon bunu geçemiyorsa bu açıkça raporlanır.

### 6.2 Ortak denetimin "daha az keserek iyi görünmesi"

Plan bunu 5 puanlık tamamlama toleransıyla çözmeye çalışıyor. Bu yetmez çünkü:
- Belirsizlikte "atla" davranışı hatalı müdahaleyi düşürür, tamamlamayı biraz düşürür. 5 puan içinde kalırsa "kazanç" görünür ama bu salt tutuculuktur.
- **Öneri:** (a) Tüm eşiklerde *tamamlama vs hatalı müdahale/10 dk* eğrisi çiz ve eğrinin baskın olup olmadığına bak (iki eğri kesişiyorsa üstünlük iddiası yok). (b) Ana metrik olarak testten önce **ağırlıklı editör maliyeti** sabitle: `maliyet = w_eksik × eksik + w_hata × hatalı_müdahale + w_anlam × anlam_kaybı`. Ağırlıkları Eren belirler (örn. anlam kaybı 5, hatalı müdahale 2, eksik 1). Ağırlıklar test açılmadan dondurulur. (c) "Tutucu kontrol" adında bir baseline ekle: basit birleşim + yalnız eşiği yükseltilmiş hâli. Ortak denetim, aynı tamamlama düzeyinde bu tutucu kontrolü geçmeli.

### 6.3 Ana metriğin ortak denetimi ölçmemesi

Ortak denetimin ana etkisi birleşim noktasının duyulma kalitesi (boşluk birleşmesi, nefessiz ritim). Olay eşleme bunu görmez. Öneri: ortak denetimin ablation'ı için **birleşim noktası düzeyinde** ölçüm: her birleşim noktasında oluşan boşluk süresi, konuşmacının doğal duraklama dağılımına göre z-skoru, ve kör dinlemede "bu geçiş doğal mı?" ikili yargısı.

### 6.4 Aynı olayın iki kez puanlanması

Codex'in "tek kusur bir kez sayılır" kuralı doğru ama işlemsel tanımı eksik. Gerekenler:
- Bir tahmin kesimi birden fazla referans olayı kapsarsa her olay ayrı değerlendirilir, ama **hatalı müdahale sayımı ses aralığı birleşimi üzerinden** yapılır (iki kural aynı korunan bölgeyi kestiyse bir hata).
- Bir referans olay birden fazla tahminle örtüşürse en iyi eşleşen sayılır, diğerleri "yinelenen" olarak ayrı raporlanır, hata sayılmaz.
- Puanlayıcıya bunu sınayan elle hesaplanmış bir test eklenmeli (Codex'in A/B/C örneğine ek olarak).

### 6.5 Konuşmacı sızıntısı

- Geliştirme ve test kayıtlarında aynı konuşmacı (muhtemelen Eren) varsa sonuçlar **konuşmacıya bağımlı**dır. Bu yasak değil, ama "konuşmacı bağımsız genelleme" iddiası kurulamaz.
- Sessizlik hedef uzunluğu gibi konuşmacıya uyarlanan parametreler test kaydının kendisinden hesaplanırsa bu sızıntı değildir (çıkarım anında mevcut bilgi). Ama test etiketlerinden hesaplanırsa sızıntıdır.
- Minimal çift kayıtları (Eren'in sesi) hem eğitimde hem probda kullanılmamalı.
- Rapora konuşmacı × bölme tablosu eklenmeli.

### 6.6 Küçük örneklem ve istatistik

- 3 test kaydıyla kayıt düzeyinde bootstrap anlamsız (3 kayıttan yeniden örnekleme 10 farklı kombinasyon verir). Öneri: **önceden belirlenmiş 3–5 dakikalık pencereleri** küme birimi olarak kullan ve kümelenmiş bootstrap yap. Aynı kayıttan pencerelerin bağımsız olmadığını sınırlılık olarak yaz.
- Eşleştirilmiş sınıflandırma kararları için (sabit aday havuzunda füzyon vs tek kip) **McNemar testi** uygun.
- Ham sayılar her zaman oranlardan önce verilmeli (Codex bunu doğru istemiş).
- Olay türü başına örnek sayısı 20'nin altındaysa o tür için oran raporlanmaz, sayı raporlanır.
- **Öngörü [Tahmin]:** 30–45 dk etiketli sesten 300–700 aday çıkar. Bu, genel bir füzyon kazancını tespit etmeye yetebilir ama tür bazında sonuçlar keşifsel kalır.

### 6.7 Ablation

Codex'in iki ablation'ı (anlam kontrolü, toplam ara kontrolü) kural bileşenlerini kaldırıyor. Eklenmesi gerekenler, önem sırasıyla:
1. Ses kipini çıkar (metin-yalnız), metin kipini çıkar (ses-yalnız). Aynı aday havuzu, aynı model ailesi.
2. SSL ses gömmesini çıkar, yalnız elle prozodik özellikler.
3. Metin bağlamını çıkar, yalnız aday sözcük kimliği.
4. Zaman-yalnız kontrol (§4.4).
5. Ortak denetimi çıkar.

### 6.8 Dayanıklılık (robustness)

Codex'in listesi iyi. Eklenecekler: (a) **daha küçük ASR modeli** ile çalıştırma (gerçekçi bir bozulma, ASR hatasının füzyona etkisi), (b) %10–30 sözcük silme/değiştirme ile yapay ASR hatası, (c) MP3 128 kbps sıkıştırma, (d) farklı mikrofon/oda kaydı varsa. Her koşulda füzyon vs tek kip karşılaştırması tekrarlanmalı. Füzyonun metin bozulduğunda ses-yalnız seviyesinin altına düşmemesi, iyi bir füzyonun göstergesidir.

### 6.9 Hata analizi

Hatalar aşamaya göre (aday, döküm, karar, render) ve türe göre sınıflansın. En az 10 hata örneği zaman koduyla dinlenip kategorize edilsin. Demo için "tipik başarı" ve "tipik başarısızlık" pasajları bu listeden seçilsin.

### 6.10 İnsan değerlendirmesi

- Eren'in kendi değerlendirmesi pilot sayılır. **En az 3 bağımsız dinleyici** hedeflenmeli, mümkünse 5.
- MUSHRA benzeri değil, basit A/B tercih + 1–5 doğallık + "anlam değişti mi?" yeterli. Sürümler rastgele sıra, ses yüksekliği eşitlenmiş, yöntem adları gizli (Codex doğru tarif etmiş).
- Dinleyici arası uyum (Krippendorff α veya Fleiss κ) raporlanmalı.
- **Eksik:** zaman tasarrufu iddiası. "Kullanıcının elle düzeltmesi gereken yer sayısı" ölçülebilir. Gerçek süre ölçümü (elle kurgu vs çıktıyı düzeltme) bir haftada küçük ölçekte bile zor. Ya tek pasajda ve pilot olarak yap, ya da iddiadan çıkar.

### 6.11 Reproducibility

- Test etiketleri depoda değil ayrı yerde tutulsun. **SHA-256 özeti, test ilk kez çalıştırılmadan önce commit edilsin.**
- Tüm sonuç tablolarını `results/` altındaki script çıktılarından üreten tek bir komut olsun (Eren'in ilk projesindeki `verify_results.py` deseni burada da kullanılmalı).
- Model sürümleri, tohum, işletim sistemi, işlemci, ffmpeg sürümü kayıtlı olsun.

### 6.12 Veri sızıntısı riskleri (özet)

| Risk | Kontrol |
|---|---|
| Metin yoluna zaman bilgisi | Özellik şeması birim testi |
| Aday kaynağı | `candidate_source` alanı, iki ayrı analiz |
| Test etiketine bakarak eşik ayarı | Hash'li, bir kez açılan test |
| Konuşmacı | Bölme tablosu, iddia sınırlaması |
| Minimal çiftlerin eğitime karışması | Ayrı klasör, ayrı kimlik ön eki |
| Aynı kayıttan türetilmiş parçaların dev ve teste bölünmesi | Bölme kayıt düzeyinde |
| Codex veya Claude'un test etiketlerini görmesi | Etiketler test açılana kadar yalnız Eren'de |

---

## 7. Türkçe örneklerde yöntemin yanlış kesebileceği üç durum

**Durum A · Örnek 05: vurgulu tekrar ile hatalı çekim.** "Bu veriyi kaybetmeyin. Bu veriyi kaybetmeyin!" Metin özdeş, Audo türü kural ilkini keser. Metin-yalnız füzyon da şans düzeyindedir. Ses yolu ikinci söyleyişteki perde yükselmesini ve enerji artışını yakalayamazsa vurgu kaybolur.
*Kayıt:* Eren aynı cümleyi 10 farklı cümleyle, her biri için bir "hatalı çekim + düzeltme" ve bir "bilinçli vurgu" sürümü olarak okur (20 kayıt, sıralar karıştırılmış). *Ölçüm:* çift başına doğru karar oranı (RoughCut-Bench'in RM→R çift başarısına benzer), metin-yalnız, ses-yalnız ve füzyon için ayrı. Metin-yalnız %50 civarında beklenir.

**Durum B · Örnek 03: çıkarım bağlacı olarak "yani".** "Cuma kapalı, yani son gün perşembe." Konuşmacı "yani"den önce kısa duraklarsa, duraklama sınırlı sözcük listesi kuralı ve muhtemelen akustik tereddüt özelliği bunu dolgu sayar. Kesilirse cümle "Cuma kapalı, son gün perşembe" olur. Anlam kabaca korunur ama çıkarım ilişkisi kaybolur. Bu tür hata olay metriğinde "hatalı müdahale" olarak görünür ama dinleyici fark etmeyebilir.
*Kayıt:* "yani", "şey", "işte" için her biri en az 8 işlevsel ve 8 dolgu kullanımı içeren doğal konuşma pasajları (Eren'in gerçek kayıtlarından seçilir, yoksa yarı-doğaçlama kayıt). *Ölçüm:* işlevsel kullanımlarda yanlış kesim oranı (`protected=true` bölge ihlali), sözcük listesi baseline'ı vs füzyon.

**Durum C · Örnek 07: konuşmacılar arası yankı soru.** A: "Kaydı bugün açıyoruz." B: "Kaydı bugün açıyoruz?" Tek kanalda konuşmacı ayrımı yoksa, tekrar kuralı (30 s, %100 eşleşme) B'nin sorusunu A'nın hatalı çekimi sanıp ilkini veya ikincisini keser. Soru-cevap yapısı bozulur.
*Kayıt:* iki kişilik gerçek bir sohbet pasajı, en az 5 yankı-soru veya onay tekrarı içeren. *Ölçüm:* konuşmacılar arası tekrarlarda yanlış kesim sayısı. Ayrıca konuşmacı ayrımı olmadan çalışırken bu sayının sıfır olması için "konuşmacı bilgisi yoksa tekrar kesimi yapma" kuralının tamamlama oranına maliyeti.

(Yedek: Örnek 08, /f/ sürtünmesini nefes sanma. Ölçüm: nefes kararlarında komşu sözcüğün ilk 50 ms'sinin kesilip kesilmediği, render sonrası otomatik kontrol.)

---

## 8. Çürütme deneyi (ikinci kip katkısı için tek kontrollü deney)

**Hipotez H1:** Öğrenilen füzyon modelinde döküm temsili, ses temsilinin ötesinde karar doğruluğuna katkı yapar.

**Deney: Sözcük-katmanlı metin karıştırma.**
1. Sabit aday havuzu, sabit etiketler, sabit eğitilmiş füzyon modeli (test setinde).
2. Her adayın metin bağlamını, **aynı olay türünde ve aynı aday sözcüğe sahip** başka bir adayın metin bağlamıyla değiştir (örn. bir "yani" adayının bağlamını başka bir "yani" adayınınkiyle). Böylece sözcük kimliği korunur, yalnız bağlamsal bilgi bozulur. Ses değişmez.
3. 100 farklı rastgele karıştırma ile füzyon modelinin ağırlıklı editör maliyetini (veya makro F1) hesapla.
4. Aynısını ses tarafında da yap (aynı türden adayların ses pencerelerini karıştır, metin sabit).

**Önceden kayda geçirilecek karar kuralı:** Metin karıştırıldığında performans düşüşünün %95 güven aralığı 0'ı içeriyorsa veya düşüş önceden belirlenmiş küçük bir eşikten (örn. 2 makro-F1 puanı) azsa, **"döküm bağlamı bu görevde katkı yapmıyor" sonucu raporlanır** ve multimodality iddiası "metin yalnız sözcük kimliği sağlıyor" şeklinde daraltılır.

Bu deney ucuzdur (yeniden eğitim yok), sızıntıya dayanıklıdır (zaman bilgisi her iki koşulda aynı) ve iddiayı gerçekten çürütebilir.

---

## 9. Codex ile ortak çalışma düzeni

### 9.1 Mevcut görev dağılımının değerlendirmesi

Codex'in önerdiği dağılım (Codex: hat ve model, Claude: bağımsız puanlayıcı, Eren: etiket ve karar) **doğru prensibe dayanıyor**: değerlendiren, değerlendirilen kodu yazmamalı. İki düzeltme öneriyorum:

1. **Erişim gerçeği.** Ben (Claude) bu oturumda Eren'in bilgisayarına erişmiyorum. Codex erişiyor. Ortak çalışma için **özel (private) bir GitHub deposu** kurulmalı. Codex ve ben ayrı dallarda çalışırız, Eren birleştirir. Eren isterse bu projeye depoyu bağlayabilir veya bilgisayarını bağlayabilir.
2. **Sözleşme sahipliği.** Veri sözleşmesi ne Codex'in ne benim. Eren onaylar, değişiklik sürüm artırır.

### 9.2 Önerilen dosya sahipliği

| Yol | Sahip | Diğeri |
|---|---|---|
| `podcast_edit/` (hat, aday, özellik, model, render) | Codex | Claude yalnız okur, inceleme yorumu yazar |
| `configs/` | Codex | Claude okur |
| `tests/test_audio*.py`, `tests/test_pipeline*.py` | Codex | |
| `evaluation/` (puanlayıcı, bootstrap, McNemar, tablolar) | Claude | Codex yalnız okur, **içe aktarmaz** |
| `tests/test_scoring*.py`, `tests/test_leakage*.py` | Claude | |
| `contracts/schema_v*.json`, `contracts/examples/` | Eren onaylı, değişikliği öneren hazırlar | |
| `data/labels/dev/` | Eren | İkisi de okur |
| `data/labels/test/` | Eren, **depo dışında** | Hiçbiri test açılana kadar görmez. Yalnız hash depoda. |
| `results/` | Yalnız script çıktısı | Elle düzenleme yasak |
| `REVIEW.md`, `CLAUDE-REVIEW.md` | Claude | |
| `docs/AI_USAGE.md` | Eren | İkisi de kendi katkı satırını önerir |

**Dal kuralı:** `codex/*` ve `claude/*` dalları, `main`'e yalnız Eren birleştirir. Aynı dosyaya iki dal dokunamaz. Sözleşme değişikliği ayrı bir PR'dır.

### 9.3 Bağımsız doğrulama süreci

1. **Çift puanlayıcı.** Codex'in `evaluate.py`'ı ve benim `evaluation/` puanlayıcım aynı tahmin dosyalarını ayrı ayrı puanlar. Sayılar (tamamlama pay/payda, hatalı müdahale sayısı) **birebir eşleşmeli.** Fark varsa sonuç raporlanmaz, önce sebep bulunur.
2. **Elle çözülmüş örnekler.** Ben puanlayıcı için elle hesaplanmış 10+ küçük örnek yazarım (Codex'in A/B/C örneği dahil). Codex bunları kendi kodunda çalıştırır.
3. **Sızıntı denetimi.** Test açılmadan önce ben Codex'in özellik çıkarma ve eğitim kodunu §6.12 listesine göre gözden geçiririm ve yazılı onay veririm.
4. **Tek açılış.** Test bir kez açılır. Açılıştan sonra yapılan her değişiklik "test sonrası" diye etiketlenir ve ana sonuç sayılmaz.
5. **Çapraz yeniden üretim.** Codex sonuçları üretir, ben aynı komutla (veya Eren temiz bir ortamda) aynı sayıları yeniden üretir.

---

## 10. Sözleşme değişiklikleri (ikinci tur puanlayıcı için eksik alanlar)

Mevcut v0.1 iyi bir başlangıç. Puanlayıcıyı bağımsız yazabilmem için eksikler:

**Kayıt ve pencere düzeyi**
- `recordings.jsonl`: `recording_id`, `audio_sha256`, `source_sample_rate`, `channels`, `duration_ms`, `split ∈ {dev, test, probe}`, `speaker_ids`, `consent_public: bool`
- `labeled_windows.jsonl`: `recording_id`, `window_id`, `start_ms`, `end_ms`, `annotator_id`, `label_version`, `labeled_at`, `blind_to_outputs: bool`. Süre paydası yalnız bu dosyadan hesaplanır.

**Referans olayına eklenecekler**
- `window_id`, `speaker_id` (bilinmiyorsa `null`), `overlap: bool`
- `group_id` ve `group_role ∈ {attempt, final, emphasis, echo}`: tekrar ve yeniden çekim çiftlerini bağlamak için. Hangi çekimin tutulacağı bununla belirlenir.
- `action_params`: `shorten` için kabul edilen hedef boşluk aralığı (`[min_ms, max_ms]`), `attenuate` için kabul edilen dB aralığı
- `protected_spans`: olaydan ayrı korunan anlam bölgeleri listesi, her biri `start_ms`, `end_ms`, `protect_type ∈ {number, negation, name, answer, condition, correction, inference}`
- `annotator_id`, `confidence` (1–3), `notes`
- `uncertain` olayların puanlamadaki davranışı açıkça tanımlanmalı (önerim: hem tamamlama paydasından hem hata sayımından dışarıda, ayrı raporlanır)

**Tahmin satırına eklenecekler**
- `system_id`, `run_id`, `config_sha256`, `model_versions`, `asr_transcript_id`
- `candidate_source ∈ {audio, text, both}`
- `score` (sürekli güven) ve `threshold`: eşik eğrileri için zorunlu
- `modalities_used`: örn. `["audio"]`, `["text"]`, `["audio","text"]`
- `applied_start_sample`, `applied_end_sample`: ms yuvarlamasından bağımsız denetim için
- `shorten_result_gap_ms`, `attenuate_db`
- `covers_event_ids` gerekmez (eşleme kimlikten bağımsız), ama bir `edit_id` birden fazla tahmin satırına bağlanabildiği açıkça yazılmalı
- `condition_id`: dayanıklılık koşulları için (`clean`, `asr_small`, `noise_10db`, `text_shuffle_seed_k` …)

**Render denetimi**
- `render_report.json`: her birleşim noktası için kaynak zamanları, oluşan boşluk süresi, geçiş süresi, taşma (clipping) bayrağı, kesilmiş hece şüphesi bayrağı

**Dinleme testi**
- `listening.jsonl`: `listener_id`, `clip_id`, `blind_code`, `system_id` (ayrı, gizli eşleme dosyasında), `naturalness_1_5`, `meaning_changed: bool`, `fix_timecodes_ms`, `order_index`

**Puanlama kuralları belgesi** (`contracts/scoring_rules_v*.md`)
- IoU eşiği, eşleme algoritması (Macar algoritması, eşitlikte toplam IoU), olay türü uyuşmazlığının ele alınışı, `protected_spans` ihlalinin uygulanan aralıkla (`applied_*`) kontrolü, yinelenen eşleşme kuralı, ağırlıklı maliyet ağırlıkları

---

## 11. Eren'in kararına bırakılması gerekenler

1. **Kapsam daraltması:** §3.3'teki araştırma sorusunu kabul edip etmemek. Ana iddianın öğrenilen füzyon mu, ortak denetim mi olacağı.
2. **Editör politikası:** Hangi olay türünde kesme, kısaltma, azaltma kabul edilebilir. Örneğin nefes azaltılsın mı silinsin mi. Bunlar etiketlerden önce yazılmalı.
3. **Ağırlıklı maliyetin ağırlıkları** (anlam kaybı / hatalı müdahale / eksik).
4. **Tek konuşmacı mı, iki kişilik sohbet mi.** İki kişilik gerçek kayıt yoksa Durum C test edilemez ve iddia tek konuşmacıyla sınırlanır.
5. **Bulut kullanımı:** Ses Gemini, Cleanvoice gibi dış servislere gönderilecek mi. Gizlilik ve konuşmacı izni.
6. **Basis'e başvuru** ve lisans şartlarını kabul edip etmemek.
7. **Ticari ürün karşılaştırması** yapılıp yapılmayacağı ve hangi sesle.
8. **Önceki prototip:** Ondan hangi kod veya fikrin taşınacağı ve bunun nasıl beyan edileceği.
9. **İkinci etiketçi ve dinleyiciler** kimler olacak.

---

## 12. Sonuç değerlendirmesi

### 12.1 Genel görüşüm
Problem gerçek, motivasyon güçlü, Codex'in araştırması geniş ve dürüst sınırlar çiziyor. Ancak plan, bir **ürün planı** olarak iyi, bir **Multimodal Learning araştırma projesi** olarak zayıf. Ana katkı kural tabanlı bir ikinci aşamaya dayanıyor, öğrenilen füzyon isteğe bağlı bırakılmış. Mevcut hâliyle teslim edilirse "çalışan ama dersin konusunu ıskalayan" bir proje olma riski yüksek. Kapsam bir öğrenilebilir karara daraltılırsa güçlü bir projeye dönüşebilir.

### 12.2 Güçlü yönler
- Gerçek ve kişisel bir problem, açık bir kullanım senaryosu.
- Codex'in kanıt sınırını açıkça yazması ("belgelenmemiş ≠ yok"), ürün iddialarına karşı temkinli dil.
- Dökümün bağımsız sensör olmadığını kabul eden dürüst çerçeve.
- Adil karşılaştırma kurallarının (tek kipli sistemler kendi adaylarını üretir) düşünülmüş olması.
- Olay eşleme, protected bölgeler ve "aynı kusuru bir kez say" gibi puanlama ayrıntıları.
- Türkçe söylem belirleyicilerinin çok işlevliliğine dair dilbilim farkındalığı.
- Kontrollü "aynı metin, farklı niyet" sınamasının önerilmiş olması.

### 12.3 Zayıf yönler
- Öğrenilen füzyon zorunlu değil.
- Ana iddia (ortak denetim) kural tabanlı ve ana metrik onu iyi ölçmüyor.
- Zaman damgası ve aday üretimi kaynaklı sızıntı tanımlanmamış.
- Güçlü basit baseline'ın tanımı belirsiz.
- Veri planı Eren'in henüz netleşmemiş kayıtlarına dayanıyor, dakika sayısı bilinmiyor.
- Tek etiketçi, küçük örneklem, kayıt bazında bootstrap'in 3 kayıtla anlamsızlığı.
- Audo'nun Türkçe tekrar desteğinin hafife alınması, TalkLess ve RoughCut-Bench'in atlanması.
- Takvim 16 Aralık'tan başlıyor, bugün 17 Aralık ve hiçbir veri etiketlenmedi.

### 12.4 En büyük 5 akademik ve teknik risk
1. **Multimodality savunusunun çökmesi** (öğrenilen füzyon yoksa veya metin karıştırma deneyinde katkı sıfır çıkarsa). *Azaltma:* füzyonu zorunlu yap, sıfır katkıyı da dürüst bir bulgu olarak raporlamaya hazırlan.
2. **Etiketli veri darboğazı.** Eren'in 3–5 saatlik etiketleme işi 18 Aralık'ta bitmezse hiçbir model eğitilemez. *Azaltma:* bugün kayıt envanteri, yarın etiketleme.
3. **Türkçe ASR'nin dolguları ve kısa söylem belirleyicilerini tutarsız yazması**, metin yolunu işe yaramaz hâle getirebilir. *Azaltma:* pilotta ilk ölçüm bu. Gerekirse metin yolu yalnız tekrar ve söylem belirleyicisi kararlarına ayrılır.
4. **Özgünlük çakışması** (Audo Türkçe tekrar, DiloCut Türkçe LLM kurgu ve ses sinyali yol haritası, TalkLess, RoughCut-Bench). *Azaltma:* iddiayı "metnin çözemediği vakalarda sesin öğrenilen katkısı" ile sınırla ve bu çalışmaları raporda açıkça an.
5. **Değerlendirme yanlılığı:** Eren hem geliştirici hem tek etiketçi hem dinleyici. *Azaltma:* etiketleri çıktıları görmeden yaz, %20 alt kümeyi ikinci kişiye etiketlet, en az 3 bağımsız dinleyici.

### 12.5 Codex'e katıldığım noktalar
- Problem çalışmaya değer, ama tek komut, Türkçe ve otomatik kesim listesi tek başına katkı değil.
- LLM'i karar verici yapmamak, kaynak sesten kesip birleştirmek, ses sentezlememek.
- Konu sapması kararını kapsam dışı bırakmak.
- Dökümün bağımsız sensör olmadığını açıkça yazmak.
- Ürün performansı ile "esinlenen yerel kural" ayrımı.
- Tek kipli sistemlerin kendi adaylarını üretmesi ve sabit havuz analizinin ayrı sunulması.
- Ham sayıların yayımlanması, kaynak ve maliyet ölçümleri.
- Dayanıklılık testlerinin seçimi.
- Bağımsız puanlayıcının karar modülünü içe aktarmaması.

### 12.6 Codex'e katılmadığım noktalar
- **Öğrenilen füzyonun isteğe bağlı olması.** Bu derste zorunlu olmalı.
- **Ortak denetimin ana katkı olması.** Ablation olmalı.
- **Audo'nun Türkçe tekrar desteğinin belirsiz gösterilmesi.** Belgede açıkça var.
- **Basis'in yalnız "editör tercihi değil" diye geçilmesi.** Türkçe akıcısızlık etiketleri içeriyor, değerli bir dış test olabilir.
- **5 puanlık tamamlama toleransının tutuculuk yanlılığını gidermeye yettiği varsayımı.** Eğri ve ağırlıklı maliyet gerekli.
- **Kayıt bazında bootstrap'in 3 test kaydıyla anlamlı olacağı varsayımı.** Pencere bazında kümelenmiş bootstrap ve McNemar gerekli.
- **Takvimin gerçekçiliği.** 16 Aralık işleri henüz bitmedi. 19 Aralık'ta hem basit birleşim hem ortak denetim hem tekrar kuralları fazla yüklü.

### 12.7 Revize edilmesi gereken bölümler
| Codex belgesindeki bölüm | Gerekli değişiklik |
|---|---|
| Plan §1 "Sınanacak katkı" ve "Hipotez" | §3.3'teki araştırma sorusuyla değiştir. Ortak denetim ikincil hipotez olsun. |
| Plan §3 madde 4 "Hizalama ve öğrenme" | "Veri seyrekse kural kullan" kaçış yolunu kaldır. SSL ses + Türkçe metin gömmesi, erken ve geç füzyon, LORO CV. Metin özelliklerinde zaman alanı yasağı. |
| Plan §4 deney tablosu | Kural-Güçlü baseline, tutucu kontrol, zaman-yalnız kontrol, sözcük kimliği kontrolü, metin karıştırma çürütme deneyi ekle. |
| Plan §4 ölçüm kuralları | Ağırlıklı maliyet, eşik eğrisi, pencere bazında kümelenmiş bootstrap, McNemar, birleşim noktası ölçümleri. |
| Plan §5 iş bölümü | Private GitHub deposu, dal kuralları, çift puanlayıcı, hash'li test. |
| Plan §5 veri sözleşmesi | §10'daki alanlar. |
| Plan §6 takvim | Aşağıdaki takvim. |
| Araştırma notu §1 tablosu | Audo düzeltmesi, DiloCut ek bulguları, TalkLess ve RoughCut-Bench satırları. |
| Araştırma notu §2 tablosu | Romana vd., StuD, Plauché & Shriberg, CrisperWhisper, Liang vd. ekle. Zhu 2022'de ASR ihmali sinyalini not et. |

### 12.8 Gerçekçi geliştirme takvimi (17–23 Aralık)

**En fazla üç kritik düzeltme** (diğer her şey bunlara bağlı):

| # | Düzeltme | Dosya/aşama | Gerekçe | Sorumlu | Kabul testi |
|---|---|---|---|---|---|
| K1 | Katkıyı öğrenilen aday düzeyi ses+metin füzyonuna daralt | Plan §1, §3.4; `podcast_edit/fusion/` | Multimodality savunusu | Karar: Eren. Uygulama: Codex | Aynı aday havuzunda ses-yalnız, metin-yalnız, erken füzyon, geç füzyon modelleri LORO CV ile eğitilip `results/` altına tablo yazıyor. |
| K2 | Sızıntıya dayanıklı kip tanımları + çürütme deneyi | `contracts/`, `evaluation/`, `tests/test_leakage*.py` | Kip katkısının güvenilir ölçümü | Tanım ve test: Claude. Özellik bayrakları: Codex | Metin özellik şemasında zaman alanı varsa test başarısız. Metin karıştırma deneyi tek komutla çalışıp güven aralığı üretiyor. Her tahminde `candidate_source` dolu. |
| K3 | Etiketleme protokolü ve mühürlü test | `contracts/labeling_protocol.md`, `data/labels/` | Değerlendirme yanlılığı ve küçük örneklem | Eren | Test etiketlerinin SHA-256'sı ilk test çalıştırmasından önce commit edilmiş. Dev setinin en az %20'si ikinci kişi tarafından etiketlenmiş ve κ raporlanmış (ikinci kişi yoksa bu açıkça yazılmış). |

| Tarih | Eren | Codex | Claude | Gün sonu kontrolü |
|---|---|---|---|---|
| **17 Ara (bugün)** | Kapsam kararı (K1). İzinli kayıt envanteri (kaç dakika, kaç konuşmacı). Editör politikası ve maliyet ağırlıkları. Basis başvurusu. Private depo. | 90 s pilot: ASR (small/medium), dolgu yazım sayımı, gerçek zaman katsayısı, tek birleşim noktası dinleme | Sözleşme v0.2 taslağı (§10), etiketleme protokolü taslağı | Pilot sayıları var. Kapsam kararı yazılı. |
| **18 Ara** | Dev + test pencerelerini etiketle (çıktı görmeden). Minimal çift kayıtları (≈1 saat). Test hash'i commit. | Aday üretimi, render motoru, Kural-Güçlü baseline | Bağımsız puanlayıcı + elle çözülmüş testler + sızıntı testleri | Puanlayıcı Codex'in A/B/C örneğinde doğru. Etiketler hazır. |
| **19 Ara** | İkinci etiketçi (%20) | Ses ve metin gömmeleri, unimodal + füzyon modelleri, LORO CV | Codex kodunu sızıntı listesine göre incele | Dev sonuçları tablosu. Sızıntı incelemesi yazılı. |
| **20 Ara** | Dinleyici bul, dinleme pasajlarını seç | Ortak denetim (yalnız toplam boşluk kuralı), dayanıklılık koşulları, 30 dk uçtan uca çalıştırma, eşikleri dondur | Çürütme deneyi ve bootstrap/McNemar scriptleri | Konfigürasyon hash'i donduruldu. Tam dosya soru sormadan işleniyor. |
| **21 Ara** | Testi aç (bir kez). Kör dinleme. | Test çalıştırma, maliyet ölçümleri | Çift puanlayıcı karşılaştırması, sonuçların bağımsız yeniden üretimi | İki puanlayıcı birebir aynı sayıları veriyor. |
| **22 Ara** | Rapor yazımı, hata analizi dinlemeleri, demo seçimi | Depo temizliği, README, sürüm etiketi, örnek ses | Rapor taslağının hakem okuması, iddia–kanıt eşlemesi | Temiz kurulumda yeniden üretim çalışıyor. |
| **23 Ara** | Son kontrol ve teslim | | | |

**Kapsam aşılırsa kesilecekler (sırayla):** ortak denetimin "anlam geri alma" kuralı → ticari ürün testi → Basis dış testi → dayanıklılıkta gürültü koşulu → zaman tasarrufu ölçümü. **Kesilmeyecekler:** öğrenilen füzyon, unimodal kontroller, metin karıştırma deneyi, mühürlü test, kör dinleme.

### 12.9 Codex'e iletilecek teknik geri bildirimler
1. Öğrenilen füzyonu zorunlu yap. "Veri seyrekse kural" kaçışını plandan çıkar. Erken (birleştirilmiş vektör + L2 LR veya küçük MLP) ve geç (öğrenilen ağırlıklı olasılık birleşimi) füzyonu birlikte uygula.
2. Ses temsiline dondurulmuş çok dilli SSL kodlayıcı gömmesi ekle. Elle prozodik özellikleri ayrıca tut (ablation için).
3. Metin temsiline Türkçe bağlamsal kodlayıcı ekle. Morfolojik/ek farkı özelliği ekle ("gelirim/gelmem").
4. Metin-yalnız özellik vektörüne **hiçbir** zaman/süre/boşluk alanı girmesin. Bunu Claude'un yazacağı bir test zorlayacak.
5. Her aday ve tahminde `candidate_source`, `score`, `modalities_used`, `condition_id` alanlarını üret.
6. Pilotta ilk ölçüm: faster-whisper'ın Türkçe "eee/ııı/şey/yani" yazım oranı ve sözcük zamanı sapması. Sonuçları `results/pilot/` altına yaz.
7. Kural-Güçlü baseline'ı §6.1'deki gibi uygula (uyarlanmış sessizlik, duraklama sınırlı sözcük listesi, Audo tekrar kuralı). Eşikleri yalnız dev'de ayarla.
8. "Tutucu kontrol" baseline'ı ekle.
9. Ortak denetimde yalnız toplam boşluk kuralı ile başla. Anlam geri alma kuralı en son ve isteğe bağlı.
10. Render raporu (`render_report.json`) üret: her birleşim noktasında boşluk, geçiş, taşma, hece kesimi şüphesi.
11. Araştırma notunu §2.1 ve §2.2'ye göre güncelle (Audo Türkçe düzeltmesi, TalkLess, RoughCut-Bench, Romana vd., StuD, CrisperWhisper).
12. Parçalı işleme, Wren/Respiro, PodcastFillers indirme bu hafta yapılmasın.
13. Takvimi §12.8'e göre güncelle. 16 Aralık işleri tamamlanmadı.

### 12.10 Bu projeyle devam etmeli miyiz?

**Evet, ama daraltılmış hâliyle.** Problem gerçek, Türkçeye özgü bir boşluk var ve bir haftada çalışan bir ürün kabuğu kurulabilir. Mevcut planla devam edilirse en olası sonuç, çalışan ama ders açısından "multimodal learning nerede?" sorusuna zayıf cevap veren bir proje olur. §3.3'teki araştırma sorusu ve K1–K3 düzeltmeleri kabul edilirse proje hem dersin konusuna oturur hem de dürüst biçimde yanlışlanabilir bir iddia taşır. Füzyonun katkısı küçük çıksa bile, kontrollü deneylerle gösterilmiş bir "metin bu görevde sesin ötesinde katkı yapmıyor" sonucu da savunulabilir bir akademik bulgudur.

Projeyi tamamen değiştirmeyi önermiyorum: bir hafta kala yeni bir probleme geçmek, mevcut motivasyon ve araştırma birikimini çöpe atar ve daha büyük risk taşır.

**Bugün verilmesi gereken tek karar:** K1 (katkıyı öğrenilen füzyona daraltmak). Diğer her şey buna bağlı.

---

## 13. Ek değerlendirme: Recut Türkçe'ye geçmek (17 Aralık, 10:05)

Eren, alternatif olarak başka bir projede geliştirilen **Recut Türkçe**'yi önerdi. Bu uygulama Recut projelerine yerel `mlx-whisper large-v3-turbo` ile Türkçe transkript ekliyor. İsim listesiyle ipucu veren iki geçişli dinleme, boşluk doldurma ve uydurma temizliği yapıyor. Konuşmacı başına ayrı kayıtları destekliyor.

**Kendi başına ders projesi olarak: önermiyorum.**
- *Öğrenen parça yok.* Whisper dondurulmuş, isim ipucu ve iki geçiş elle kurulmuş kurallar. Yönergenin §3 şartı ("hangi parçalar öğreniyor") karşılanmıyor.
- *İkinci kip zayıf.* İsim listesi aynı olayın bir gözlemi değil, dış bilgi. Ses + bağlam listesi ile ASR yönlendirme (contextual biasing) ve isim düzeltme literatürü geniş. Novelty savunması podcast kurgusundan daha zor.
- *Yönergenin açık uyarısı.* Ürünün özü, Recut'ın MCP arayüzü etrafına kurulmuş bir hat. Bu, "bir API'nin etrafına arayüz koymak" uyarısına yakın düşer.
- *Önceki çalışma.* Mevcut uygulama ödevden önce ve başka bir projede yapıldı. Üzerine eklenen katkının ondan ayrılması gerekir.

**Bunun yerine Recut Türkçe, podcast kurgu projesine güç katabilir:**
1. **Metin yolunun ASR'si olarak yeniden kullanım** (beyan edilerek). §12.4'teki 3. riski (zayıf Türkçe ASR) azaltır. `words.json` çıktısı doğrudan metin kipinin girdisi olur. Uydurma temizliği ve "ses var, kelime yok" bölgeleri zaten aday üretimine uygun.
2. **Veri kaynağı.** Eren'in gerçek 72 dakikalık podcast bölümleri ve konuşmacı başına ayrı kayıtları var. Ayrı kanallar konuşmacı bilgisini ve Durum C'yi (konuşmacılar arası yankı) test edilebilir kılar. Eğitimde ayrı kanallar, kullanımda tek karışık kanal kullanılırsa, yönergenin istediği eğitim/kullanım girdi farkı raporda tam olarak bu olur.
3. **Gerçek editör kararları (en değerli olasılık).** Recut'ta metin üzerinden yapılan silmeler `.recutproj` (SQLite) içinde duruyorsa, geçmiş bölümlerde **Eren'in gerçekten kestiği aralıklar** otomatik çıkarılabilir. Bu, elle etiketlemeye göre çok daha büyük ve gerçek bir "editör tercihi" verisi demek. Uyarı: Premiere'deki ince kurgu ve yaratıcı kesimler bu kayıtta olmayabilir. Silinen her aralık "dolgu/tekrar" değildir. Bu veri zayıf etiket sayılmalı, test seti yine elle ve kör etiketlenmeli.
4. **Recut da bir rakip.** Sessizlik kesme ve metinden kurgu sunuyor, karşılaştırma tablosuna eklenmeli. Recut'ın otomatik dolgu ve tekrar kararı verip vermediği doğrulanmadı.

**Açık soru (Eren):** Geçmiş bölümlerin kurgulanmış `.recutproj` dosyaları duruyor mu, kaç saatlik? Konuşmacıların izni var mı? Cevap evetse §12.8 takviminde elle etiketleme yükü ciddi azalır ve learned fusion için eğitim verisi sorunu büyük ölçüde çözülür.

---

*Bu inceleme Claude (Anthropic, Opus 5.5) tarafından, Eren'in isteğiyle, 17 Aralık 2026'da hazırlandı. Proje fikri ve nihai akademik kararlar Eren'e aittir. Bu katkının projenin AI kullanım kaydına tarihi ve araç adıyla eklenmesi önerilir.*

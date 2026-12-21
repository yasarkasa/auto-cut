"""Recut Türkçe transkripsiyon motoru.

Kullanım: transkript.py SES.f32 MODEL_KLASORU CIKTI.json DUZ.json [ISIMLER.json] [--sessizligi-at]
          transkript.py --dolgu SES.f32 GIRIS.json CIKTI.json [DIGER_KISI.json ...]
SES.f32: 16 kHz, mono, float32 ham örnekler. İlerleme, stdout'a satır satır JSON olarak yazılır.
Ağ kullanmaz.

İsim listesi verilirse kayıt iki kez dinlenir: bir kez düz, bir kez isimler modele ipucu verilerek.
İpucu isimleri düzeltir ama bazen konuşma atlatır veya olmayan isim yazar. Bu yüzden düz geçiş esas
alınır; ipuçlu geçişten yalnızca sesçe açıkça benzeyen isimler aktarılır, zayıf olanlar öneri kalır.

Çıktıdaki "notes", kullanıcının kulakla bakması gereken yerlerdir: süresi sözüne göre fazla uzun
kelimeler, yazılamayan konuşma ve aktarılmayan isim önerileri.
DUZ.json düz geçişin önbelleğidir; varsa yeniden hesaplanmaz.

--sessizligi-at: kişi başına ayrı mikrofon dosyaları içindir. Diğeri konuşurken dosya uzun süre sessiz
kalır; Whisper orada metin uydurur. Sessizlikler çıkarılıp konuşma dinletilir, zamanlar geri çevrilir.
"""
import bisect
import difflib
import importlib
import json
import os
import re
import sys
import unicodedata

HIZ = 16000
PARCA_SN = 300.0      # hedef parça uzunluğu
ARAMA_SN = 20.0       # sınır, hedefin bu kadar çevresinde en sessiz noktaya konur
PENCERE_SN = 0.4
MIN_SURE = 0.02       # bundan kısa "kelime" bağımsız bırakılmaz
# Whisper'ın sessizlikte uydurduğu bilinen Türkçe kalıplar.
UYDURMA = re.compile(
    r"altyaz[ıi] ?m\.? ?k\W*|(?:kanal[ıi]ma |l[üu]tfen )?abone ol\w*\W*|(?:bizi )?izledi[ğg]iniz i[çc]in te[şs]ekk[üu]r(?:ler| eder\w*)\W*"
)
SOYLENEMEZ = 0.06     # sn/hece; bundan hızlı konuşulmaz
JENERIK = re.compile(r"altyaz[ıi] ?m\.? ?k\W*")  # altyazı dosyası imzası; konuşmada geçmez
YENIDEN_PAYI = 0.6
KESME = "'’ʼ`´"


def bildir(**k):
    print(json.dumps(k, ensure_ascii=False), flush=True)


def parcalar(ses, np):
    """[(başlangıç, bitiş)] örnek dizinleri; sınırlar düşük sesli noktalarda."""
    n, bas, sonuc = len(ses), 0, []
    adim, pencere = int(0.05 * HIZ), int(PENCERE_SN * HIZ)
    while n - bas > int((PARCA_SN + ARAMA_SN) * HIZ):
        a = bas + int((PARCA_SN - ARAMA_SN) * HIZ)
        b = min(n, bas + int((PARCA_SN + ARAMA_SN) * HIZ))
        kare = np.concatenate([[0.0], np.cumsum(ses[a:b].astype(np.float64) ** 2)])
        yer = np.arange(0, b - a - pencere, adim)
        en_iyi = int(yer[np.argmin(kare[yer + pencere] - kare[yer])])
        sinir = a + en_iyi + pencere // 2
        sonuc.append((bas, sinir))
        bas = sinir
    sonuc.append((bas, n))
    return sonuc


KISIK = -72      # dBFS; bundan zayıf ses konuşma sayılmaz
PARCA = 0.05     # sn; sessizlik ararken bakılan adım


def duzeyler(ses, np):
    kare = int(PARCA * HIZ)
    n = len(ses) // kare
    return 20 * np.log10(np.sqrt(np.mean(ses[: n * kare].reshape(n, kare) ** 2, axis=1)) + 1e-9)


def kisik_adalar(db, np):
    """Arka plandan belirgin yüksek, en az 1 sn süren ses bölümleri: [(ilk kare, son kare)]."""
    kisik = db > max(KISIK, np.percentile(db, 10) + 12)
    sonuc, a, n = [], None, len(db)
    for i in range(n + 1):
        ses_var = i < n and kisik[max(0, i - 3): i + 4].any()  # 0,15 sn'lik araları köprüle
        if ses_var and a is None:
            a = i
        elif not ses_var and a is not None:
            if i - a >= 26:
                sonuc.append((a, i))
            a = None
    return sonuc


def sessizligi_at(ses, np):
    """Uzun sessizlikleri çıkarır. (kısa ses, harita); harita: [(yeni başlangıç, eski başlangıç, uzunluk)] örnek."""
    kare = int(PARCA * HIZ)
    db = duzeyler(ses, np)
    sesli = db > -70
    if not sesli.any():
        return ses[:0], []
    konusma = db > max(-70, np.percentile(db[sesli], 90) - 32)
    for a, b in kisik_adalar(db, np):
        if not konusma[a:b].any():
            konusma[a:b] = True
    parca = []
    for i in np.flatnonzero(konusma):
        a, b = max(0, int(i) - 8), int(i) + 9  # iki yanda 0,4 sn pay
        if parca and a - parca[-1][1] < 14:     # 0,7 sn'den kısa kalan boşluğu bölme
            parca[-1][1] = b
        else:
            parca.append([a, b])
    harita, yeni = [], 0
    for a, b in parca:
        a, b = a * kare, min(len(ses), b * kare)
        harita.append((yeni, a, b - a))
        yeni += b - a
    return np.concatenate([ses[a: a + u] for _, a, u in harita]), harita


def atilan_kisik_ses(ses, harita, np):
    """Sessizlik sanılıp atılan kısık ses bölümleri, asıl zamanda: [(başlangıç, bitiş)] sn."""
    kare = int(PARCA * HIZ)
    db = duzeyler(ses, np)
    tutulan = np.zeros(len(db), bool)
    for _, a, u in harita:
        tutulan[a // kare: (a + u) // kare] = True
    sonuc = []
    for a, b in kisik_adalar(db, np):
        i = a
        while i < b:
            j = i
            while j < b and not tutulan[j]:
                j += 1
            if j - i >= 20:
                sonuc.append((i * PARCA, j * PARCA))
            i = j + 1
    return sonuc


def geri_cevir(kelimeler, harita):
    """Sessizliği atılmış sesteki kelime zamanlarını asıl dosyanın zamanına taşır."""
    if harita is None:
        return kelimeler
    baslar = [y / HIZ for y, _, _ in harita]
    sonuc = []
    for k in kelimeler:
        # Birleşme noktasına taşan kelime, çoğunun bulunduğu parçaya aittir.
        y, e, u = harita[max(0, bisect.bisect_right(baslar, (k["start"] + k["end"]) / 2) - 1)]
        a, b = max(k["start"], y / HIZ), min(k["end"], (y + u) / HIZ)
        a, b = round(a + (e - y) / HIZ, 3), round(b + (e - y) / HIZ, 3)
        sonuc.append({**k, "start": a, "end": b})
    return sonuc


def aralik_cevir(k, harita):
    """Birden çok parçaya yayılabilen bir aralığın iki ucunu ayrı ayrı asıl zamana taşır."""
    if not harita:
        return k
    def tasi(t, son):
        # Uç tam sınırdaysa başlangıç sonraki, bitiş önceki parçaya aittir.
        o = t * HIZ
        uygun = [h for h in harita if (h[0] < o if son else h[0] <= o)] or harita[:1]
        yeni, asil, n = uygun[-1]
        return round((asil + min(max(o - yeni, 0), n)) / HIZ, 3)
    return {**k, "start": tasi(k["start"], False), "end": tasi(k["end"], True)}


def birlestir(ham, sure):
    """Whisper parçalarını Recut kelimelerine çevirir.

    ham: [(metin, başlangıç, bitiş)]; metnin başındaki boşluk yeni kelime demektir.
    """
    kelimeler = []
    for metin, bas, bit in ham:
        temiz = metin.strip()
        if not temiz:
            continue
        ek = bool(kelimeler) and (
            not metin[:1].isspace()
            or temiz[0] in KESME
            or not any(c.isalnum() for c in temiz)
        )
        if ek:
            kelimeler[-1][0] += temiz
            kelimeler[-1][2] = max(kelimeler[-1][2], bit)
        else:
            kelimeler.append([temiz, bas, bit])

    # Zamanları sırala, kaynağın içinde tut, çakışmayı kaldır.
    onceki = 0.0
    for k in kelimeler:
        k[1] = min(max(k[1], onceki, 0.0), sure)
        k[2] = min(max(k[2], k[1]), sure)
        onceki = k[2]

    # Süresi olmayanları komşusuna kat.
    sonuc, bekleyen = [], None
    for k in kelimeler:
        if bekleyen:
            k = [bekleyen[0] + " " + k[0], bekleyen[1], k[2]]
            bekleyen = None
        if k[2] - k[1] < MIN_SURE:
            if sonuc:
                sonuc[-1][0] += " " + k[0]
                sonuc[-1][2] = max(sonuc[-1][2], k[2])
            else:
                bekleyen = k
        else:
            sonuc.append(k)
    cikti = []
    for t, a, b in sonuc:
        # Katılan kelimeler Recut'ta ayrı ayrı seçilebilsin: süreyi harf sayısına göre paylaştır.
        p = t.split()
        if len(p) > 1 and (b - a) / sum(map(len, p)) * min(map(len, p)) >= MIN_SURE:
            birim, konum = (b - a) / sum(map(len, p)), a
            for x in p:
                cikti.append({"text": x, "start": round(konum, 3), "end": round(konum + len(x) * birim, 3)})
                konum += len(x) * birim
        else:
            cikti.append({"text": t, "start": round(a, 3), "end": round(b, 3)})
    denetle(cikti, sure)
    return cikti


def uydurmayi_at(kelimeler):
    """Whisper'ın konuşma arasına sıkıştırdığı bilinen kalıpları siler: altyazı imzası veya söylenemeyecek kadar kısa süren tam kalıp.

    Yalnızca kalıbın kendi kelimeleri silinir; yanındaki söz kalır.
    """
    sonuc, i = [], 0
    while i < len(kelimeler):
        for n in range(6, 0, -1):
            g = kelimeler[i:i + n]
            metin = " ".join(k["text"] for k in g).lower().replace("i\u0307", "i")
            if len(g) == n and UYDURMA.fullmatch(metin) and (JENERIK.fullmatch(metin) or g[-1]["end"] - g[0]["start"] < SOYLENEMEZ * len(re.findall("[aeıioöuü]", metin))):
                i += n
                break
        else:
            sonuc.append(kelimeler[i])
            i += 1
    return sonuc


def denetle(kelimeler, sure):
    onceki = 0.0
    for k in kelimeler:
        if not k["text"] or not (onceki <= k["start"] < k["end"] <= sure + 0.01):
            raise ValueError(f"geçersiz kelime zamanı: {k}")
        onceki = k["end"]


def sade(metin):
    """Karşılaştırma biçimi: küçük harf, aksansız, noktalamasız, Türkçe ek ayrılmış."""
    metin = re.split("[" + KESME + "]", metin)[0]
    metin = metin.replace("İ", "i").replace("I", "i").replace("ı", "i").lower()
    metin = unicodedata.normalize("NFD", metin)
    return "".join(c for c in metin if c.isalnum())


def isim_parcalari(isimler):
    """Listedeki isimlerin ayırt edici kelimeleri (kısa ve sıradan olanlar hariç)."""
    # Küçük harfle yazılan kayıtlar terimdir ("mizansen"); kısa olanları günlük sözcüklerle karışır.
    return {p for i in isimler for k in re.split(r"[\s\-]+", i) if len(p := sade(k)) >= (4 if k[:1].isupper() else 99 if i[:1].isupper() else 6)}


def ek_koru(eski, yeni):
    """Eski kelimenin ekini korur: ipuçlu geçiş eki yuttuysa geri koyar, fazladan ek duyduysa atar."""
    m = re.search("[" + KESME + r"]\w+\W*$", eski)
    y = re.search("[" + KESME + r"](\w+)(\W*)$", yeni)
    if m and not y:
        return yeni.rstrip(".,!?…") + m.group(0)
    if y and not m:
        # "Sicilyayı" → "Sicilia'yı" ek içerir; "Sicilya" → "Sicilia'yı" içermez.
        ekli = re.sub(r"\W", "", eski).lower().endswith(y.group(1).lower())
        return yeni if ekli else yeni[: y.start()] + y.group(2)
    return yeni


def yazimi_al(eski, yeni):
    """Eski kelimenin ekini ve noktalamasını koruyup yalnızca kökün yazımını yenisinden alır."""
    kok = r"\w+(?:-\w+)*"
    e, y = re.search(kok, eski), re.search(kok, yeni)
    return eski[:e.start()] + y.group(0) + eski[e.end():] if e and y else eski


def benzer(a, b):
    return difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()


def yankiyi_at(ipuclu, hedef):
    """Modelin konuşma yerine isim listesini tekrarladığı bölümleri ("Semih, POSER, MECRA, Sinekedi,") siler."""
    def sayilan(k):
        return "," in k["text"] and any(sade(p) in hedef for p in re.split(r"[\s\-,]+", k["text"]))
    isaret = [sayilan(k) for k in ipuclu]
    yanki = [i for i, k in enumerate(ipuclu)
             if (isaret[i] and sum(isaret[max(0, i - 4): i + 5]) >= 4) or "," in k["text"].rstrip(",")]
    # Listenin virgülsüz ucu ("Ahmet", "Letterboxd.") da gitsin.
    sil = {j for i in yanki for j in (i - 1, i, i + 1) if j in yanki or (0 <= j < len(ipuclu) and sade(ipuclu[j]["text"]) in hedef and (j > i or ipuclu[j]["text"][-1] not in ".?!…"))}
    return [k for i, k in enumerate(ipuclu) if i not in sil]


def isimleri_aktar(duz, ipuclu, isimler, kutuphane=()):
    """Düz geçişi korur; açıkça aynı söz olan isimlerin yazımını ipuçlu geçişten alır.

    (kelimeler, düzeltme sayısı, öneriler) döndürür. Kelime eklemez, sözcük yutmaz. Kanıt zayıfsa metin
    değişmez, ipuçlu geçişin duyduğu isim öneri olarak bildirilir.
    """
    hedef = isim_parcalari([*isimler, *kutuphane])
    # Kütüphanedeki ad bu bölümle ilgisiz olabilir ("Fielder" ~ "Wilder"). Kullanıcı yazmadıysa ve düz geçiş adı
    # en az iki kez tam duymadıysa daha yüksek benzerlik aranır.
    gecen = [sade(k["text"]) for k in duz]
    temkinli = {p for p in hedef - isim_parcalari(isimler) if gecen.count(p) < 2}
    ipuclu = yankiyi_at(ipuclu, hedef)

    def adlar(metin):
        return [sade(p) for p in re.split(r"[\s\-]+", metin) if sade(p) in hedef]

    def isim_mi(k):
        return bool(adlar(k["text"]))

    a, b = [sade(k["text"]) or k["text"] for k in duz], [sade(k["text"]) or k["text"] for k in ipuclu]
    sonuc, sayi, oneriler = [], 0, []
    for tur, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        eski, yeni = duz[i1:i2], ipuclu[j1:j2]
        if tur == "equal":
            # Aynı kelime: zaman düz geçişten, yazım (aksan, büyük harf) ad ise ipuçludan.
            for e, y in zip(eski, yeni):
                sonuc.append({**e, "text": yazimi_al(e["text"], y["text"])} if isim_mi(y) and abs(e["start"] - y["start"]) < 2 else e)
            continue
        if tur != "replace":
            sonuc += eski
            continue
        kalan = list(eski)
        j = 0
        while j < len(yeni):
            if not isim_mi(yeni[j]):
                j += 1
                continue
            s = j
            while j < len(yeni) and isim_mi(yeni[j]) and (j == s or (yeni[j]["start"] - yeni[j - 1]["end"] < 0.5 and yeni[j - 1]["text"][-1] not in ".?!…")):
                j += 1
            grup = yeni[s:j]
            bas, bit = grup[0]["start"], grup[-1]["end"]
            ort = [k for k in kalan if min(k["end"], bit) - max(k["start"], bas) > 0.5 * min(k["end"] - k["start"], bit - bas)]
            if not ort:
                continue
            # Örtüşen kelimelerin isme sesçe en çok benzeyen bitişik dilimi; kalanı ("işte" gibi) yerinde durur.
            ad = "".join(sade(k["text"]) for k in grup)
            benzerlik, x, y = max(
                (benzer("".join(sade(k["text"]) for k in ort[x:y]), ad), x, y)
                for x in range(len(ort)) for y in range(x + 1, len(ort) + 1)
            )
            dilim = ort[x:y]
            eski_metin, yeni_metin = " ".join(k["text"] for k in dilim), " ".join(k["text"] for k in grup)
            eksilen = [p for p in adlar(eski_metin) if p not in adlar(yeni_metin)]
            # Sıradan bir sözcük ("bazen") olabilecek küçük harfli metin için neredeyse birebir benzerlik iste.
            # Cümle başındaki tek kelimenin ("Bazen") büyük harfi de ad olduğunu göstermez.
            sira = next(n for n, k in enumerate(kalan) if k is dilim[0])
            once = kalan[sira - 1] if sira else (sonuc[-1] if sonuc else None)
            cumle_basi = len(dilim) == 1 and (once is None or once["text"][-1:] in ".?!…")
            siradan = all(k["text"][:1].islower() for k in dilim) or (cumle_basi and not any(c in eski_metin for c in KESME))
            yeterli = benzerlik >= (0.85 if siradan else 0.8 if temkinli.intersection(adlar(yeni_metin)) else 0.7)
            if len(dilim) == len(grup):
                yeterli = yeterli and all(benzer(sade(o["text"]), sade(g["text"])) >= 0.5 for o, g in zip(dilim, grup))
                grup = [{**o, "text": ek_koru(o["text"], g["text"])} for o, g in zip(dilim, grup)]
            else:
                # Kelime sayısı değişiyorsa ("Jean Marie" → "Jean-Marie") yalnızca birleşme/ayrılma kabul.
                yeterli = yeterli and benzerlik >= 0.75
                alt, ust = dilim[0]["start"], dilim[-1]["end"]
                oran = (ust - alt) / max(bit - bas, 1e-6)
                grup = [{"text": k["text"], "start": round(alt + (k["start"] - bas) * oran, 3), "end": round(alt + (k["end"] - bas) * oran, 3)} for k in grup]
                grup[-1]["text"] = ek_koru(dilim[-1]["text"], grup[-1]["text"])
                yeterli = yeterli and all(k["end"] - k["start"] >= MIN_SURE for k in grup)
            if eksilen or not yeterli:
                if not eksilen and benzerlik >= 0.3 and sade(eski_metin) != sade(yeni_metin):
                    oneriler.append({"tur": "isim", "start": dilim[0]["start"], "end": dilim[-1]["end"], "text": eski_metin, "oneri": yeni_metin})
                continue
            ilk = next(n for n, k in enumerate(kalan) if k is dilim[0])
            kalan[ilk:ilk + len(dilim)] = grup
            sayi += 1
        sonuc += kalan
    # İpuçlu geçiş yardım etmese de listedeki adın farklı yazılmış hâli: harfleri aynıysa yazımı düzelt, benzerse öner.
    yazim = {sade(p): re.split("[" + KESME + "]", p)[0] for ad in [*isimler, *kutuphane] for p in re.split(r"[\s\-]+", ad) if len(sade(p)) >= 4 and p[:1].isupper()}
    bakilan = list(oneriler)
    for n, k in enumerate(sonuc):
        s = sade(k["text"])
        if len(s) < 4 or not k["text"][:1].isupper() or any(o["start"] < k["end"] and k["start"] < o["end"] for o in bakilan):
            continue
        if s in yazim:
            govde = re.split("[" + KESME + r"]|\W*$", k["text"])[0]
            if govde != yazim[s] and "-" not in govde:
                sonuc[n] = {**k, "text": yazim[s].strip(".,!?…") + k["text"][len(govde):]}
                sayi += 1
        elif yazim:
            b, ad = max((benzer(s, y), y) for y in yazim)
            if b >= (0.9 if not n or sonuc[n - 1]["text"][-1:] in ".?!…" else 0.85):  # cümle başında "Bazı" ~ "Bazin"
                oneriler.append({"tur": "isim", "start": k["start"], "end": k["end"], "text": k["text"], "oneri": yazim[ad]})
    return sonuc, sayi, sorted(oneriler, key=lambda o: o["start"])


def es_yazimlar(kayitlar):
    """Liste kayıtlarını ayırır: "auteur = otor, otör" → ad "auteur", düzeltmeler {("otor",): "auteur", …}."""
    adlar, esler = [], {}
    for k in kayitlar:
        ad, _, sag = k.partition("=")
        ad = ad.strip()
        if ad:
            adlar.append(ad)
            for y in sag.split(","):
                parca = tuple(p for p in (sade(x) for x in y.split()) if p)
                if parca:
                    esler[parca] = ad
    return adlar, esler


def es_yazim_duzelt(kelimeler, esler):
    """Kullanıcının listede verdiği yanlış yazımları birebir eşleşince doğrusuyla değiştirir. (kelimeler, düzeltme sayısı)"""
    uzunluklar = sorted({len(e) for e in esler}, reverse=True)
    sonuc, sayi, i = [], 0, 0
    while i < len(kelimeler):
        for n in uzunluklar:
            dilim = kelimeler[i:i + n]
            ad = esler.get(tuple(sade(k["text"]) for k in dilim))
            # Arada noktalama veya boşluk varsa ayrı sözlerdir.
            if not ad or any(re.search(r"\W$", a["text"]) or b["start"] - a["end"] > 0.5 for a, b in zip(dilim, dilim[1:])):
                continue
            metin = " ".join(k["text"] for k in dilim)
            bas = re.match(r"^\W*", metin).group(0)
            son = re.search("([" + KESME + r"]\w+)?\W*$", dilim[-1]["text"]).group(0)
            parca = ad.split()
            alt, ust = dilim[0]["start"], dilim[-1]["end"]
            if (ust - alt) / len(parca) < MIN_SURE:
                continue
            if len(parca) == n:
                yeni = [{**k, "text": p} for k, p in zip(dilim, parca)]
            else:
                adim = (ust - alt) / len(parca)
                yeni = [{"text": p, "start": round(alt + x * adim, 3), "end": round(alt + (x + 1) * adim, 3)} for x, p in enumerate(parca)]
                yeni[-1]["end"] = ust
            yeni[0]["text"] = bas + yeni[0]["text"]
            yeni[-1]["text"] += son
            sonuc += yeni
            sayi += 1
            i += n
            break
        else:
            sonuc.append(kelimeler[i])
            i += 1
    return sonuc, sayi


def ebeveyn_bekcisi():
    """Uygulama kapanırsa (stdin biterse) motor da kapansın."""
    while os.read(0, 4096):
        pass
    os._exit(9)


class Duzey:
    """Sesin 20 ms'lik düzeyleri ve konuşma eşiği."""

    KARE = 0.02

    def __init__(self, ses, kelimeler, np, esik=None):
        kare = int(self.KARE * HIZ)
        n = len(ses) // kare
        db = 20 * np.log10(np.sqrt(np.mean(ses[: n * kare].reshape(n, kare) ** 2, axis=1)) + 1e-9)
        dolu = np.zeros(n, bool)
        for k in kelimeler:
            dolu[int(k["start"] / self.KARE): int(k["end"] / self.KARE) + 1] = True
        self.esik = esik if esik is not None else np.median(db[dolu]) - 15 if dolu.any() else 0
        self.birikim = np.concatenate([[0], np.cumsum(db > self.esik)])

    def sesli(self, a, b):
        """[a, b) aralığında konuşma düzeyindeki süre (sn)."""
        son = len(self.birikim) - 1
        i, j = min(son, max(0, round(a / self.KARE))), min(son, max(0, round(b / self.KARE)))
        return float(self.birikim[max(i, j)] - self.birikim[i]) * self.KARE

    def adalar(self, a, b, ara=1.0):
        """[a, b) içindeki ses adaları: aralarında en az `ara` sn sessizlik olan bölümler."""
        son = min(len(self.birikim) - 1, round(b / self.KARE))
        sonuc = []
        for i in range(round(a / self.KARE), son):
            if self.birikim[i + 1] > self.birikim[i]:
                x = i * self.KARE
                if sonuc and x - sonuc[-1][1] < ara and x - sonuc[-1][0] < 20:
                    sonuc[-1][1] = x + self.KARE
                else:
                    sonuc.append([x, x + self.KARE])
        return sonuc


def fazla_uzun(k, duzey, pay=0.7):
    """Kelimenin sesli süresi sözüne göre fazlaysa içinde yazılmamış başka söz olabilir."""
    return duzey.sesli(k["start"], k["end"]) > pay + 0.06 * len(sade(k["text"]))


# Yeniden dinlemeye değer eşik düşük, kullanıcıya bildirme eşiği yüksek: liste okunabilir kalsın.
NOT_UZUN = 1.0
NOT_BOSLUK = 1.2
DOLGU = re.compile(r"e+m*|i+|a+|(?:h[aei]*)+|(?:h?m)+")  # sade() biçiminde; "ıı" → "ii"


def eslestir(eski, yeni):
    """İki kelime dizisini sıra koruyarak, sesçe benzerlik ve zaman yakınlığıyla eşler: [(i, j)]."""
    e, y = [sade(k["text"]) for k in eski], [sade(k["text"]) for k in yeni]
    n, m = len(e), len(y)
    puan = [[0.0] * (m + 1) for _ in range(n + 1)]
    yol = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n - 1, -1, -1):
        for j in range(m - 1, -1, -1):
            b = benzer(e[i], y[j]) if e[i] and y[j] else float(eski[i]["text"] == yeni[j]["text"])
            uzak = abs(eski[i]["end"] - yeni[j]["end"])
            es = puan[i + 1][j + 1] + b - 0.15 * uzak if b >= 0.7 and uzak < 2.5 else -1
            puan[i][j], yol[i][j] = max((es, 2), (puan[i + 1][j], 1), (puan[i][j + 1], 0))
    ciftler, i, j = [], 0, 0
    while i < n and j < m:
        if yol[i][j] == 2:
            ciftler.append((i, j))
            i, j = i + 1, j + 1
        elif yol[i][j] == 1:
            i += 1
        else:
            j += 1
    return ciftler


def aradakiler(kelimeler, is_, pay, ses, np, model):
    """Bir işin zaman aralığını, yakınındaki en çok `pay` kelimeyle birlikte yeniden dinler.

    Çevredeki tanınan kelimeler arasında kalan yeni kelimeleri döndürür; komşu kelime tanınmazsa None.
    """
    ilk, son, a, b = is_
    s0, s1 = ilk, son
    while s0 and ilk - s0 < pay and a - kelimeler[s0 - 1]["end"] < 3 + pay / 3 and b - kelimeler[s0 - 1]["start"] < 24:
        s0 -= 1
    bas = kelimeler[s0]["start"] - 0.15 if s0 < ilk else max(a - 0.1 * pay, kelimeler[ilk - 1]["end"] if ilk else 0)
    while s1 < len(kelimeler) and s1 - son < pay and kelimeler[s1]["start"] - b < 3 + pay / 3 and kelimeler[s1]["end"] - bas < 28:
        s1 += 1
    bit = kelimeler[s1 - 1]["end"] + 0.15 if s1 > son else min(b + 0.1 * pay, kelimeler[son]["start"] if son < len(kelimeler) else len(ses) / HIZ)
    bas, bit = max(0.0, bas), min(len(ses) / HIZ, bit)
    if bit - bas > 29:
        return None
    ham = dinle(ses[int(bas * HIZ): int(bit * HIZ)], np, model, None, lambda sn: None)
    yeni = birlestir([(t, x + bas, y + bas) for t, x, y in ham], len(ses) / HIZ)
    if UYDURMA.search(" ".join(k["text"] for k in yeni).lower()):
        return None
    cevre = kelimeler[s0:s1]
    es = eslestir(cevre, yeni)
    sol = [c for c in es if c[0] < ilk - s0]
    sag = [c for c in es if c[0] >= son - s0]
    # Pencereye giren komşu kelime tanınmalı; yoksa neyin yeni olduğu bilinemez.
    if (s0 < ilk and (not sol or sol[-1][0] != ilk - s0 - 1)) or (s1 > son and (not sag or sag[0][0] != son - s0)):
        return None
    return yeni[sol[-1][1] + 1 if sol else 0: sag[0][1] if sag else len(yeni)]


def isleri_bul(kelimeler, duzey, tam):
    """Yeniden dinlenecek yerler: [(ilk, son, başlangıç, bitiş)]; [ilk, son) kelime dilimi, boşlukta boş."""
    isler = []
    for i in range(len(kelimeler) + 1):
        a = kelimeler[i - 1]["end"] if i else 0.0
        b = kelimeler[i]["start"] if i < len(kelimeler) else tam
        if b - a >= 1 and duzey.sesli(a + 0.1, b - 0.1) >= 0.6:
            for x, y in duzey.adalar(a + 0.1, b - 0.1):
                if duzey.sesli(x, y) >= 0.4:
                    isler.append([i, i, x, y])
        if i < len(kelimeler) and fazla_uzun(kelimeler[i], duzey):
            isler.append([i, i + 1, kelimeler[i]["start"], kelimeler[i]["end"]])
    # Birbirine değen işleri birleştir.
    sonuc = []
    for k in isler:
        o = sonuc[-1] if sonuc else None
        if o and k[0] == o[1] and k[2] - o[3] < 1 and k[3] - o[2] < 18 and not (o[0] == o[1] == k[0] == k[1]):
            o[1], o[3] = k[1], k[3]
        else:
            sonuc.append(k)
    return sonuc


def yeniden_dinle(kelimeler, ses, np, model, ilerle=lambda oran: None, kisik=None):
    """Şüpheli uzun kelimeleri ve yazılmamış konuşmayı kısa pencerelerde yeniden dinler.

    Değişiklik yalnızca iki ayrı pencere aynı sözü duyar ve eski kelimeler yerinde kalırsa yapılır.
    Çözülemeyenler not olur. (kelimeler, notlar, eklenen kelime sayısı)

    `kisik` verilirse yalnızca bu zaman aralıkları, düşük ses eşiğiyle dinlenir.
    """
    if not kelimeler:
        return kelimeler, [], 0
    duzey = Duzey(ses, kelimeler, np, None if kisik is None else KISIK)
    tam = len(ses) / HIZ
    sonuc, notlar, eklenen, son_i = [], [], 0, 0
    if kisik is None:
        isler = isleri_bul(kelimeler, duzey, tam)
    else:
        isler = [(i, i, a, b) for a, b in kisik for i in [sum(k["end"] <= a + 0.1 for k in kelimeler)]
                 if i == len(kelimeler) or kelimeler[i]["start"] >= b - 0.1]
    for sira, is_ in enumerate(isler):
        ilerle(sira / len(isler))
        ilk, son, x, y = is_
        sonuc += kelimeler[son_i:ilk]
        son_i = son
        eski = kelimeler[ilk:son]
        alt = sonuc[-1]["end"] if sonuc else 0.0
        ust = kelimeler[son]["start"] if son < len(kelimeler) else tam
        dinlenen = [aradakiler(kelimeler, is_, 5, ses, np, model)]
        if eski:
            yeni = uzlas(eski, dinlenen * 2, alt, ust, duzey)
            if yeni is not None:  # ilk dinleme bir şey değiştirmeyecekse ikincisine gerek yok
                dinlenen.append(aradakiler(kelimeler, is_, 9, ses, np, model))
                yeni = uzlas(eski, dinlenen, alt, ust, duzey)
        else:
            # Boşluk: konuşma tamamen atlanmış olabilir. En az iki dinleme büyük ölçüde anlaşırsa eklenir.
            yeni = None
            for pay in (9, 2):
                if yeni is None and (dinlenen[0] is None or any(not DOLGU.fullmatch(sade(k["text"])) for k in dinlenen[0])):
                    dinlenen.append(aradakiler(kelimeler, is_, pay, ses, np, model))
                    yeni = cogunluk(dinlenen, alt, min(ust, y + 0.5), duzey)
        if yeni is None:
            yeni = eski
        eklenen += len(yeni) - len(eski)
        sonuc += yeni
        # Geride kalan şüpheler. Yalnızca "ııı", "eee" gibi sesler duyulduysa bildirmeye değmez.
        duyulan = [k for k in dinlenen[0] or [] if not DOLGU.fullmatch(sade(k["text"]))]
        bos_pay = NOT_BOSLUK if duyulan or dinlenen[0] is None else 2.5
        onceki = max(alt, x)
        for k in yeni + [{"start": min(ust, y), "end": ust, "text": ""}]:
            if duzey.sesli(onceki, k["start"]) >= bos_pay:
                notlar.append({"tur": "bosluk", "start": round(onceki, 3), "end": round(k["start"], 3), "text": "",
                               "oneri": " ".join(d["text"] for d in duyulan) if ilk == son else ""})
            if k["text"] and fazla_uzun(k, duzey, NOT_UZUN):
                notlar.append({"tur": "uzun", "start": k["start"], "end": k["end"], "text": k["text"]})
            onceki = k["end"]
    return sonuc + kelimeler[son_i:], notlar, eklenen


def cogunluk(dinlenen, alt, ust, duzey):
    """Boşlukta duyulan söz: kelimelerinin çoğu başka bir dinlemede de geçen dinleme; yoksa None."""
    listeler = [[k for k in d if sade(k["text"]) and not DOLGU.fullmatch(sade(k["text"]))] for d in dinlenen if d]
    en_iyi, destek = None, 0
    for i, a in enumerate(listeler):
        for j, b in enumerate(listeler):
            n = len(eslestir(a, b)) if i != j and a and b else 0
            if n > destek and n >= 0.7 * len(a) and n >= 0.5 * len(b):
                en_iyi, destek = a, n
    if en_iyi is None:
        return None
    sonuc, onceki = [], alt
    for k in en_iyi:
        a, b = round(max(k["start"], onceki), 3), round(min(k["end"], ust), 3)
        if b - a >= MIN_SURE and duzey.sesli(a, b) >= min(0.06, (b - a) / 2):
            sonuc.append({"text": k["text"], "start": a, "end": b})
            onceki = b
    return sonuc or None


def uzlas(eski, dinlenen, alt, ust, duzey):
    """İki dinlemenin anlaştığı kelimeler; kanıt yetmiyorsa None."""
    if any(d is None for d in dinlenen):
        return None
    ilk, ikinci = [[k for k in d if sade(k["text"])] for d in dinlenen]
    ilk, ikinci = [[k for k in d if not DOLGU.fullmatch(sade(k["text"])) or sade(k["text"]) in {sade(e["text"]) for e in eski}] for d in (ilk, ikinci)]
    if not ilk or len(ilk) != len(ikinci) or any(benzer(sade(x["text"]), sade(y["text"])) < 0.7 for x, y in zip(ilk, ikinci)):
        return None
    # Eski kelimelerin hepsi yeni dinlemede de bulunmalı.
    es = eslestir(eski, ilk)
    if len(es) != len(eski):
        return None
    metin = {j: eski[i]["text"] for i, j in es}
    sonuc, onceki = [], alt
    for j, k in enumerate(ilk):
        a, b = round(max(k["start"], onceki), 3), round(min(k["end"], ust), 3)
        # Her kelimenin altında gerçekten ses olmalı.
        if b - a < MIN_SURE or duzey.sesli(a, b) < min(0.06, (b - a) / 2):
            return None
        sonuc.append({"text": metin.get(j, k["text"]), "start": a, "end": b})
        onceki = b
    return sonuc


def dinle(ses, np, model, ipucu, ilerle):
    """Sesi bir kez yazıya döker; ham kelimeleri döndürür.

    `ipucu` verilirse her parça için çağrılır (başlangıç, bitiş sn); None dönerse o parça dinlenmez.
    """
    import mlx.core as mx
    import mlx_whisper

    modul = importlib.import_module("mlx_whisper.transcribe")
    taban = [0.0]

    class Cubuk:
        def __init__(self, *a, **k):
            self.kare = 0

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def update(self, n):
            self.kare += n
            ilerle(taban[0] + self.kare / 100)

    modul.tqdm = type("tqdm", (), {"tqdm": Cubuk})
    # Kütüphane ipucunu yalnızca ilk 30 saniyede kullanıyor; her pencereye ver.
    asil = getattr(modul, "_asil_secenekler", modul.DecodingOptions)
    modul._asil_secenekler = asil
    simdiki = [None]
    modul.DecodingOptions = (lambda **k: asil(**{**k, "prompt": simdiki[0]})) if ipucu else asil
    mx.random.seed(0)  # aynı kayıt her seferinde aynı sonucu versin

    ham = []
    for bas, bit in parcalar(ses, np):
        kayma = bas / HIZ
        taban[0] = kayma
        if ipucu:
            simdiki[0] = ipucu(kayma, bit / HIZ)
            if not simdiki[0]:
                ilerle(bit / HIZ)
                continue
        # Tam dijital sessizlikte Whisper uydurma metin üretir; atla.
        if bit > bas and np.abs(ses[bas:bit]).max() > 1e-5:
            r = mlx_whisper.transcribe(
                ses[bas:bit],
                path_or_hf_repo=model,
                language="tr",
                word_timestamps=True,
                verbose=None,
                condition_on_previous_text=False,
                temperature=(0.0, 0.2, 0.4),
            )
            for s in r["segments"]:
                for w in s.get("words", []):
                    ham.append((w["word"], float(w["start"]) + kayma, min(float(w["end"]) + kayma, bit / HIZ)))
            mx.clear_cache()
        ilerle(bit / HIZ)
    return ham


IPUCU_SINIRI = 200    # modelin ipucu için kullanabildiği yaklaşık belirteç sayısı
EN_COK_TERIM = 5      # bunların en çok bu kadarı küçük harfle yazılan terimdir; terimler adların yerini almasın
EN_COK_AD = 20        # bir parçanın ipucuna kütüphaneden en çok bu kadar ad girer; uzun liste ipucunu zayıflatır
ILGI = 0.74           # kütüphanedeki adın o bölümde geçmiş olabileceğini gösteren en düşük ses benzerliği
UZAK_ILGI = 0.84      # başka serinin başlığı altındaki ad için aranan benzerlik
UZAK_CEZA = 0.2       # ve sıralamada geriye atılma payı; bu videonun adlarının yerini almasın
OKUNUS = [("sch", "s"), ("sh", "s"), ("ch", "c"), ("ph", "f"), ("th", "t"), ("ck", "k"), ("qu", "k"), ("q", "k"), ("x", "ks"),
          ("w", "v"), ("j", "c"), ("y", "i"), ("ou", "u"), ("oo", "u"), ("ee", "i"), ("ea", "i"), ("z", "s")]


def okunus(s):
    """Yabancı yazımı Türkçe kulağa yaklaştırır: "jeanmarie" ile "canmeri" benzer çıksın."""
    for a, b in OKUNUS:
        s = s.replace(a, b)
    return re.sub(r"(.)\1", r"\1", s)


def ad_puanlari(kelimeler, kutuphane):
    """Bu metinde, yanlış yazılmış da olsa, geçiyor olabilecek kütüphane adları: {ad: (en yüksek benzerlik, kaç kez)}."""
    def ikili(s):
        return {s[i:i + 2] for i in range(len(s) - 1)}

    # Her ad bütünüyle ve ayırt edici parçalarıyla aranır ("Fielder" → "Nathan Fielder").
    bicimler = []
    for no, ad in enumerate(kutuphane):
        p = [sade(x) for x in re.split(r"[\s\-]+", ad) if sade(x)]
        for b in {"".join(p)} | ({x for x in p if len(x) >= 6} if ad[:1].isupper() else set()):
            if len(b) >= 4:
                bicimler += [(no, v, ikili(v)) for v in {b, okunus(b)} if len(v) >= 3]
    dizin = {}
    for n, (_, _, i) in enumerate(bicimler):
        for x in i:
            dizin.setdefault(x, []).append(n)
    sozler = [sade(p) for k in kelimeler for p in k["text"].split()]
    obekler = {}
    for n in (1, 2, 3):
        for i in range(len(sozler) - n + 1):
            o = "".join(sozler[i:i + n])
            if 4 <= len(o) <= 40:
                obekler[o] = obekler.get(o, 0) + 1
    puan = {}
    for o, kez in obekler.items():
        yakin = {}
        for v in {o, okunus(o)}:
            oi, ortak = ikili(v), {}
            for x in oi:
                for n in dizin.get(x, ()):
                    ortak[n] = ortak.get(n, 0) + 1
            for n, c in ortak.items():
                no, b, bi = bicimler[n]
                if 2 * c >= 0.34 * (len(oi) + len(bi)):
                    yakin[no] = max(yakin.get(no, 0), benzer(v, b))
        for no, y in yakin.items():
            if y >= ILGI:
                e = puan.get(kutuphane[no], (0, 0))
                puan[kutuphane[no]] = (max(e[0], y), e[1] + kez)
    return puan


def ilgililer(kelimeler, kutuphane, bolum=None, uzak=()):
    """Parçada geçiyor olabilecek adlar, en olası önce. `bolum`: bütün kaydın puanları; kayıtta sık geçen ad öne alınır. `uzak`: başka serilerin adları."""
    puan, bolum = ad_puanlari(kelimeler, kutuphane), bolum or {}
    puan = {a: p for a, p in puan.items() if a not in uzak or p[0] >= UZAK_ILGI}
    sira = sorted(puan, key=lambda a: (-(puan[a][0] + 0.03 * min(8, bolum.get(a, (0, 0))[1]) - (UZAK_CEZA if a in uzak else 0)), a))
    terimler = [a for a in sira if a[:1].islower()][:EN_COK_TERIM]
    return [a for a in sira if not a[:1].islower() or a in terimler][:EN_COK_AD]


def ipucu_hazirla(isimler):
    """İsimleri modelin ipucu sınırına (yaklaşık 200 belirteç) sığdırır. (belirteçler, sığmayanlar)"""
    from mlx_whisper.tokenizer import get_tokenizer

    t = get_tokenizer(True, num_languages=100, language="tr", task="transcribe")
    alinan, disarida = [], []
    for i in isimler:
        if len(t.encode(" " + ", ".join(alinan + [i]) + ".")) <= IPUCU_SINIRI:
            alinan.append(i)
        else:
            disarida.append(i)
    return t.encode(" " + ", ".join(alinan) + "."), disarida


# Dolgu sesleri ("eee", "ııı", "mmm"). Whisper bunları çoğunlukla yazmaz, süresini komşu kelimeye katar
# veya boşluk bırakır. Yalnızca iki kelime arasında, tek başına söylenenler eklenir; kelimeye yapışık
# olanlar kesilince kötü duyulduğu için aranmaz (POSER 3'te kelime içi adayların çoğu yanlış çıktı,
# boşluktakilerin dinlenen 6'sı da doğruydu, 17 Aralık 2026).
DOLGU_YAZI = "eee"
DOLGU_KARE = 0.02
DOLGU_SURE = (0.25, 2.5)   # sn
DOLGU_KOMSU = 0.15         # sn; başka kişinin sözüne bu kadar yakınsa eklenmez


def _adalar(maske, ara):
    """Ardışık True kare grupları; `ara` kareden kısa boşluklar köprülenir: [(i, j)]."""
    s, a, bos, son = [], None, 0, 0
    for i, m in enumerate(list(maske) + [False] * (ara + 1)):
        if m:
            if a is None:
                a = i
            bos, son = 0, i
        elif a is not None:
            bos += 1
            if bos > ara:
                s.append((a, son + 1))
                a = None
    return s


def _perde(ses, a, b, np):
    """[a, b) sn aralığında 40 ms pencerelerde periyodiklik (0-1) ve perde (Hz)."""
    w, p, f = int(0.04 * HIZ), [], []
    lo, hi = HIZ // 400, HIZ // 70
    for t in np.arange(a, b - 0.04, 0.02):
        x = ses[int(t * HIZ): int(t * HIZ) + w].astype(np.float64)
        x = x - x.mean()
        r = np.correlate(x, x, "full")[w - 1:]
        if r[0] <= 0:
            p.append(0.0); f.append(0.0); continue
        i = lo + int(np.argmax(r[lo:hi]))
        p.append(r[i] / r[0]); f.append(HIZ / i)
    return np.array(p), np.array(f)


def dolgu_mu(ses, a, b, np):
    """Uzun, perdesi sabit, tınısı durağan, sesli bir ünlü mü? (sürtünmeli ünsüz, nefes, gülme değil)"""
    n = int(DOLGU_KARE * HIZ)
    x = ses[int(a * HIZ): int(b * HIZ)]
    k = x[: len(x) // n * n].reshape(-1, n)
    if len(k) < 3:
        return False
    zcr = float(np.median(np.mean(np.abs(np.diff(np.sign(k), axis=1)) > 0, axis=1)))
    spek = np.log(np.abs(np.fft.rfft(k * np.hanning(n), n=512, axis=1))[:, 4:160] + 1e-6)
    spek = spek - spek.mean(axis=1, keepdims=True)
    spek = spek / (np.linalg.norm(spek, axis=1, keepdims=True) + 1e-9)
    durgun = float(np.median(np.sum(spek[1:] * spek[:-1], axis=1)))
    p, f = _perde(ses, a, b, np)
    if not len(p):
        return False
    sesli = float(np.mean(p > 0.5))
    fs = f[p > 0.5]
    kayma = float(np.std(np.log2(fs)) * 12) if len(fs) > 3 else 99.0   # yarım ton
    return sesli >= 0.8 and durgun >= 0.80 and zcr <= 0.12 and kayma <= 2.5


def dolgulari_bul(ses, kelimeler, np, digerleri=()):
    """Kelime yazılmamış yerlerdeki tek başına dolgu sesleri: [{"text", "start", "end"}]."""
    n = int(DOLGU_KARE * HIZ)
    m = len(ses) // n
    if not kelimeler or m == 0:
        return []
    db = 20 * np.log10(np.sqrt(np.mean(ses[: m * n].reshape(m, n).astype(np.float64) ** 2, axis=1)) + 1e-9)
    dolu = np.zeros(m, bool)
    for k in kelimeler:
        dolu[int(k["start"] / DOLGU_KARE): int(k["end"] / DOLGU_KARE) + 1] = True
    esik = np.median(db[dolu]) - 15
    yasak = np.zeros(m, bool)
    for k in digerleri:
        yasak[max(0, int((k["start"] - DOLGU_KOMSU) / DOLGU_KARE)): int((k["end"] + DOLGU_KOMSU) / DOLGU_KARE) + 1] = True
    sonuc = []
    for i, j in _adalar((db > esik) & ~dolu, 2):
        a, b = i * DOLGU_KARE, j * DOLGU_KARE
        if not DOLGU_SURE[0] <= b - a <= DOLGU_SURE[1] or yasak[i:j].any():
            continue
        if dolgu_mu(ses, a, b, np):
            sonuc.append({"text": DOLGU_YAZI, "start": round(a, 2), "end": round(b, 2)})
    return sonuc


def dolgu_main(ses_yolu, giris, cikti, *diger_yollar):
    """--dolgu: Whisper çalıştırmadan, hazır transkripte dolgu seslerini ekler."""
    import numpy as np

    ses = np.fromfile(ses_yolu, dtype=np.float32)
    veri = json.load(open(giris, encoding="utf-8"))
    digerleri = [k for y in diger_yollar for k in json.load(open(y, encoding="utf-8"))["words"]]
    eklenen = dolgulari_bul(ses, veri["words"], np, digerleri)
    kelimeler = sorted(veri["words"] + eklenen, key=lambda k: k["start"])
    yaz(cikti, kelimeler, veri.get("notes", []), veri.get("duration", len(ses) / HIZ))
    bildir(durum="dolgu", sayi=len(eklenen))
    return 0


def yaz(yol, kelimeler, notlar, sure):
    veri = {"engine": "whisper", "model": "large-v3-turbo", "language": "tr", "duration": round(sure, 4), "notes": notlar, "words": kelimeler}
    with open(yol + ".yaziliyor", "w", encoding="utf-8") as f:
        json.dump(veri, f, ensure_ascii=False, indent=1)
    os.replace(yol + ".yaziliyor", yol)


def main(ses_yolu, model, cikti, duz_yolu, isim_yolu=None, sessizligi_cikar=False):
    import threading

    import numpy as np

    threading.Thread(target=ebeveyn_bekcisi, daemon=True).start()
    ses = np.fromfile(ses_yolu, dtype=np.float32)
    tam_sure = len(ses) / HIZ
    harita = None
    if sessizligi_cikar:
        tam_ses = ses
        ses, harita = sessizligi_at(ses, np)
        print(f"sessizlik atıldı: {tam_sure:.0f} sn → {len(ses) / HIZ:.0f} sn", file=sys.stderr, flush=True)
        if not len(ses):
            bildir(durum="hata", kod="konusma_yok")
            return 3
    sure = len(ses) / HIZ
    liste = json.load(open(isim_yolu, encoding="utf-8")) if isim_yolu else {}
    # "bolum": her parçada ipucu olan adlar. "kutuphane": yalnızca geçiyor olabileceği parçada kullanılanlar.
    isimler, _ = es_yazimlar(liste.get("bolum", []))
    kutuphane, esler = es_yazimlar(liste.get("kutuphane", []))
    uzak = set(es_yazimlar(liste.get("uzak", []))[0])
    hazir = os.path.exists(duz_yolu)
    # Aşama ağırlıkları: ilk dinleme 1, yeniden dinleme 0,6, isimli dinleme 1 (POSER 3'te ölçülen sürelere göre).
    toplam = max(0.01, (0 if hazir else 1 + YENIDEN_PAYI) + (1 if isimler or kutuphane else 0))
    biten = [0]

    def ilerle(sn):
        bildir(durum="ilerleme", oran=round((biten[0] + min(1, sn / sure)) / toplam, 4), agirlik=toplam)

    if hazir:
        veri = json.load(open(duz_yolu, encoding="utf-8"))
        kelimeler, notlar = veri["words"], veri["notes"]
    else:
        kelimeler = birlestir(dinle(ses, np, model, None, ilerle), sure)
        biten[0] = 1
        if not kelimeler:
            bildir(durum="hata", kod="konusma_yok")
            return 3
        ham_sayi = len(kelimeler)
        kelimeler = uydurmayi_at(kelimeler)
        silinen = ham_sayi - len(kelimeler)
        kelimeler, notlar, eklenen = yeniden_dinle(kelimeler, ses, np, model, lambda o: ilerle(o * YENIDEN_PAYI * sure))
        biten[0] = 1 + YENIDEN_PAYI
        kelimeler, notlar = geri_cevir(kelimeler, harita), [aralik_cevir(k, harita) for k in notlar]
        if harita:
            # Ana dinlemeyi bozmamak için atılan kısık sesler ayrıca, yerinde dinlenir.
            kelimeler, n2, e2 = yeniden_dinle(kelimeler, tam_ses, np, model, kisik=atilan_kisik_ses(tam_ses, harita, np))
            notlar, eklenen = sorted(notlar + n2, key=lambda n: n["start"]), eklenen + e2
        denetle(kelimeler, tam_sure)
        print(f"uydurma silinen: {silinen} · yeniden dinlemede eklenen: {eklenen} · kalan şüphe: {len(notlar)}", file=sys.stderr, flush=True)
        yaz(duz_yolu, kelimeler, notlar, tam_sure)
    sayi = 0
    if isimler or kutuphane:
        disarida = ipucu_hazirla(isimler)[1]
        if disarida:
            bildir(durum="sigmadi", isimler=disarida)
        kullanilan, bolum = set(), ad_puanlari(kelimeler, kutuphane)

        def ipucu(a, b):
            z = aralik_cevir({"start": a, "end": b}, harita)
            secilen = isimler + ilgililer([k for k in kelimeler if z["start"] - 1 <= k["start"] <= z["end"] + 1], kutuphane, bolum, uzak)
            if not secilen:
                return None
            kalan = ipucu_hazirla(secilen)[1]
            alinan = [x for x in secilen if x not in kalan]
            kullanilan.update(alinan)
            return ipucu_hazirla(alinan[::-1])[0]    # model ipucunun sonuna daha çok bakar; en olası ad sonda

        ipuclu = geri_cevir(birlestir(dinle(ses, np, model, ipucu, ilerle), sure), harita)
        kelimeler, sayi, oneriler = isimleri_aktar(kelimeler, ipuclu, isimler, [x for x in kutuphane if x in kullanilan])
        if esler:
            kelimeler, es = es_yazim_duzelt(kelimeler, esler)
            sayi += es
            # Düzeltilen yer için öneri artık gereksiz.
            oneriler = [o for o in oneriler if o["text"] in " ".join(k["text"] for k in kelimeler if k["end"] > o["start"] and k["start"] < o["end"])]
        print(f"kütüphane: {len(kutuphane)} ad, kullanılan {len(kullanilan)}", file=sys.stderr, flush=True)
        notlar = sorted(notlar + oneriler, key=lambda n: n["start"])
        denetle(kelimeler, tam_sure)
    yaz(cikti, kelimeler, notlar, tam_sure)
    bildir(durum="bitti", kelime=len(kelimeler), duzeltme=sayi)
    return 0


if __name__ == "__main__":
    if sys.argv[1:2] == ["--dolgu"]:
        sys.exit(dolgu_main(*sys.argv[2:]))
    arg = [a for a in sys.argv[1:] if a != "--sessizligi-at"]
    sys.exit(main(*arg[:5], sessizligi_cikar="--sessizligi-at" in sys.argv))

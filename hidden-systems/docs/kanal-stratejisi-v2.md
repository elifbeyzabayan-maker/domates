# LATE EDITION — Kanal stratejisi v2 (özgün konu dönemi)

*10 Aralık 2026. v1'in (`kanal-stratejisi.md`) yerini konu seçimi ve yapay zekâ politikası açısından alır;
üretim hattı ve paketleme kuralları geçerliliğini korur.*

## 1. Kanalın kimliği (tek cümle)

**"Bir zamanlar ön sayfaya çıkmış, bugün neredeyse kimsenin anlatmadığı gerçek hikâyeler — o gün basılmış gazetenin kendisiyle."**

- Dil: İngilizce (anlatım), sade, belgesel tonu. Korku kanalı **değil**: konular karışık (spor/dayanıklılık, sahtekârlık,
  bilim, tuhaf mahkeme davaları, sosyal tarih, felaket). Kan, vahşet, cinayet ayrıntısı ön planda olmaz.
- Kanalın imzası: gazete sayfasının kendisi, kameranın satıra yaklaşması, vurgulanan satır. Bunu yapay zekâyla üretilmiş
  "tarih" kanallarının yapamadığı tek şey olarak öne çıkarıyoruz: **her cümle bir arşiv sayfasına bağlı.**
- Hedef izleyici: tarih meraklısı, "bunu hiç duymamıştım" anını seven, 25–55 yaş, ABD/İngiltere/Kanada/Avustralya.

## 2. Konu seçimi — neden popüler konulardan uzaklaşıyoruz

Titanic, Lizzie Borden, Houdini gibi konular arama hacmi yüksek ama yüzlerce kanal (çoğu yapay zekâ ile) aynısını yapıyor.
Küçük bir kanal bu konularda ne aramada ne önerilerde öne geçemez; üstelik YouTube'un "seri üretim / birbirinin yerine geçen
içerik" tespiti tam bu tür kopya konularda devreye giriyor. Shorts akışı ise arama değil **yenilik** ödüllendirir:
izleyici daha önce görmediği bir hikâyede kaydırmayı bırakır.

### Özgünlük puanı (her aday konu için, 0–10)

| Ölçüt | Puan |
|---|---|
| İngilizce Wikipedia'da kendi sayfası yok | +3 (sayfa var ama olay bir alt başlıksa +1) |
| Web aramasında son 10 yılda ≤ 3 modern makale | +2 |
| YouTube'da aynı olay için belgesel/video bulunmuyor (web aramasıyla kontrol) | +2 |
| O dönem birden fazla gazetede ön sayfa/büyük başlık olmuş (kaynak zenginliği) | +2 |
| Tek cümlede anlatılabilen bir "kanca" var | +1 |

**7 ve üstü → üret. 5–6 → ancak çok güçlü kancası varsa. 4 ve altı → üretme.**
Popüler konular (mevcut 12 video) bu ölçekte 1–3 alır: zaten üretildikleri için yayınlanacaklar ama takvimde özgün
videoların arasına serpiştirilecek, kanalın yüzü onlar olmayacak.

### İlk özgün konu listesi (araştırma: 10 Aralık 2026)

| # | Konu | Kanca | Ana kaynak | Puan |
|---|---|---|---|---|
| 1 | **Edward Payson Weston, 1909–1910**: 70 yaşında New York→San Francisco yürüyüşü, 100 gün hedefini kaçırması, ertesi yıl tersini 77 günde yapması | "He failed at 70. At 71 he walked it back — faster." | 1909–1910 günlük gazete haberleri | 7 |
| 2 | **Bowery'de yapılan deniz yılanı (1893)**: ülkeyi dolaşan "Karayiplerde yakalanmış" canavarın New York'ta samanla doldurulduğunun ortaya çıkması | "Crowds paid to see it. It was stuffed with straw." | Savannah Morning News 23.02.1893 | 8 |
| 3 | **Hayalet yüzünden boşanma davası (Lanark, Illinois, 1893)** | "She sued for divorce. The reason: a ghost." | New North-West 22.04.1893; Anaconda Standard 09.04.1893 | 8 |
| 4 | **Yoksulların açık artırması (Maine, 1897)**: kasabaların bakamadığı yoksulları "en düşük teklifi verene" vermesi | "The lowest bidder got the poor." | Kennebec Journal 01.06.1897 | 6 |
| 5 | **İki yıl ölü sanılan çiftçi (Billings, 1902)** | "They mourned him for two years. Then he came home." | Billings Gazette 12.12.1902 | 7 |
| 6 | **"Uçan Hollandalı çözüldü" (1907)**: hayalet gemi efsanesine gazetelerin bulduğu açıklama | "The ghost ship was a rock." | Hawaiian Star 02.02.1907 | 6 |
| 7 | **İnsan Sinek Harry Gardiner (1922)**: 1.518. binasına tırmanan adam | "1,518 buildings. No ropes." | Bridgeport Times 05.10.1922 | 6 |

Her konu üretimden önce: kaynaklar `sources.json`, iddialar `claims.json`; doğrulanamayan ayrıntı senaryoya girmez.

## 3. YouTube'un yapay zekâ / "özgün olmayan içerik" filtresine takılmamak

**Gerçek durum (YouTube'un kendi açıklamaları):** Yapay zekâ kullanmak yasak değil. Para kazanmayı engelleyen şey
kanalın bütün olarak "seri üretilmiş, tekrar eden, şablon" görünmesi ve videoda üreticinin kendi katkısının olmaması
("inauthentic content", Temmuz 2025'te "repetitious content"ten yeniden adlandırıldı). Gerçekçi sentetik içerik için
Studio'da "altered or synthetic content" kutusu işaretlenir; YouTube bunun erişimi düşürmediğini söylüyor.
Kaynaklar: [YouTube Yardım – sentetik içerik bildirimi](https://support.google.com/youtube/answer/14328491),
[Search Engine Journal](https://www.searchenginejournal.com/youtube-updates-monetization-policy-on-inauthentic-content/),
[Social Media Today](https://www.socialmediatoday.com/news/youtube-updates-monetization-policy-inauthentic-content/).

**Bizim riskimiz:** 12 videonun hepsi aynı şablonda: sepya, aynı ses, aynı yapı, aynı başlık kartı, aynı 6 müzik.
Bu, tek tek videolardan çok **kanal düzeyinde** "seri üretim" sinyali verir.

### Kurallar (her yeni videoda uygulanır)

1. **Format çeşitliliği:** Her uzun video şu üç kalıptan biri olur ve art arda iki video aynı kalıbı kullanmaz:
   - *Tek gün* (bir olayın 24 saatini gazete sayfalarıyla anlatmak, 5–7 dk),
   - *Takip* (bir hikâyenin haftalar/aylar boyunca gazetelerde nasıl ilerlediği, 8–11 dk),
   - *Mini dosya* (tek sayfa, tek tuhaf haber; 2–4 dk).
2. **Görünüm çeşitliliği:** `look.grade` dönüşümlü (sepia / cool / nötr), müzik her videoda farklı parça (`music-library/`
   16 kamu malı kayıt), geçiş tipi değişken, kapak düzeni A/B dönüşümlü.
3. **Editör notu:** Her videonun sonunda 15–25 sn'lik "Editor's note": arşivde neyin bulunamadığı, gazetelerin neyi yanlış
   yazdığı, kaynakların çeliştiği yer. Bu, YouTube'un aradığı "yorum/özgün bakış" katkısıdır ve uydurma değil, kaynak karşılaştırmasıdır.
4. **İnsan katkısı (kullanıcıdan öneri):** Mümkünse kanal sahibinin kendi sesiyle 5–10 sn'lik bir giriş/kapanış cümlesi,
   ya da yorumlara sabitlenmiş kendi yazdığı bir not. Bu, kanalın en güçlü "gerçek kişi" sinyalidir.
5. **Bildirim:** Studio'da "Altered or synthetic content" → seslendirme yapay olduğu için **Evet**. Açıklamaya:
   "Narration: synthetic voice (Kokoro TTS). Research, script and editing: LATE EDITION." Anlatım araçlar hakkında doğru olmalı.
6. **Hacim sınırı:** Haftada en fazla 2 uzun video + günde en fazla 1 Short. Aynı gün iki uzun video yok.
   Ani toplu yükleme (bir günde 5–10 video) seri üretim sinyalidir — yapılmaz.
7. **Kaynaklar açıklamada:** Her videoda gazete adı + tarih + sayfa + Library of Congress bağlantısı. Bu hem güven hem özgünlük sinyali.
8. **Başlık/kapak:** Clickbait ama doğru. Kapaktaki her söz kaynakta olmalı.

## 4. Shorts

- Her uzun videodan 2–3 Short; her Short tek bir şaşırtıcı bilgi taşır, ilk 2,5 sn büyük kanca yazısı.
- Ölçüm: Studio → her Short → "Kaydırarak geçenler / İzlemeye devam edenler". Hedef: izlemeye devam eden ≥ %40.
  Eski Shorts %22'deydi.
- Shorts başlığı soru değil, olgu: "1893: crowds paid to see a sea serpent made of straw".

## 5. Haftalık ölçüm

| Metrik | Hedef (ilk 60 gün) |
|---|---|
| Uzun video tıklama oranı | ≥ %4 |
| Ortalama izlenme yüzdesi | ≥ %35 |
| Short "izlemeye devam" | ≥ %40 |
| Özgün vs popüler konu karşılaştırması | İzlenme/gösterim oranı ayrı tabloda tutulur |

İki hafta sonunda özgün konular popüler konulardan daha iyi tutuyorsa takvim tamamen özgün konulara kayar.

## 6. Düzeltme (10 Aralık 2026): video uzunlukları

İlk 12 "uzun" video 1,5–3,5 dakika çıktı; bu, strateji belgelerindeki 8–10 dakikalık hedefle çelişiyor. Karar:
- Bu videolar "mini dosya" olarak, haftada en fazla 1 tane ve yıl dönümlerine denk getirilerek yüklenir.
- Yeni özgün videolar "takip" formatında 6–9 dakika hedeflenir (Deniz yılanı 6:22). Weston (4:10) kullanıcı onaylarsa 7–8 dakikaya uzatılır.
- Kanalın büyüme aracı Short'lar; uzun videolar izleyiciyi kanala bağlayan derinlik katmanı.

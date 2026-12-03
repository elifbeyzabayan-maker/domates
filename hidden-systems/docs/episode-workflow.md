# Hidden Systems — Bölüm Üretim Rehberi

Kullanıcı yalnızca bir **konu** verir. Bu rehber, konudan YouTube'a yüklemeye hazır pakete kadar her adımı tanımlar.
İlk bölüm (`projects/suez-ever-given`) bu rehberle üretildi — şüphede kaldığında oraya bak.

## Kanal formatı (değiştirme)
- **Dil:** İngilizce anlatım + İngilizce altyazı. Kanal: "When Hidden Systems Fail" tarzı mini belgesel —
  gerçek bir olay/somut bir nesne üzerinden görünmeyen sistemi anlatmak.
- **Süre:** 7–10 dk, ~1.000–1.400 kelime, 30–40 sahne.
- **Yedi bölüm:** Hook (0:00–0:40) → Question → Origins → Mechanism → Hidden Consequences → Bigger Picture → Revelation.
  Kancanın sorusu sonda cevaplanır. Her 60–90 sn'de yeni bir soru/yeniden kanca.
- **Ton:** sakin, merak uyandıran, abartısız. Kısa cümleler. "You" dili. Klişe yok
  ("delve", "tapestry", "in today's world", "carefully timed dance", art arda "It's not X, it's Y").
  Sayılar seslendirme için yazıyla ("nine point six billion dollars").
- **Ses:** ElevenLabs, Brian (`nPczCjzI2devNBz1zQrb`), `eleven_v4`. Kullanıcı başka ses istemedikçe değiştirme.

## 0. Ortam hazırlığı (her yeni oturumda)
```bash
cd hidden-systems
bash scripts/setup.sh                      # npm ci, eSpeak, .env, Chromium yolu, testler, test render
grep -q '^ELEVENLABS_API_KEY=' .env || echo 'ELEVENLABS_API_KEY=proxy-injected' >> .env
```
- ElevenLabs anahtarı **ortamda ağ sırrı** olarak kayıtlı; proxy enjekte eder. `.env`'deki değer yer tutucudur.
  401 alırsan kullanıcıdan `request_credential` ile (host `api.elevenlabs.io`, başlık `xi-api-key`) iste.
- Ağ izinleri ortamda kayıtlı: NASA (`images-api.nasa.gov`, `images-assets.nasa.gov`), Library of Congress
  (`www.loc.gov`, `tile.loc.gov`). Kalan kredi: `curl -s -H "xi-api-key: proxy-injected" https://api.elevenlabs.io/v1/user/subscription`.

## 1. Araştırma (`npm run hs -- research <slug> --title "..."`)
- WebSearch ile 8–12 arama. Tarih, rakam ve olaylar için **birincil/kurumsal kaynak** tercih et (UNCTAD, ILO, resmi
  kurum, büyük haber ajansı). Kaynaklar çelişiyorsa iddia `disputed`; kaynak bulunamazsa `unverified` → senaryoya girmez.
- `research/sources.json` (url, publisher, publishedAt veya "undated", accessedAt, type) ve
  `research/claims.json` (İngilizce iddia metni, sourceIds, status, notes) yaz.
- Hatırladığın rakamlara güvenme; ilk bölümde "369 gemi" yanlış çıktı (doğrusu "400'den fazla").

## 2. Senaryo (`projects/<slug>/scenario.json`)
- Her sahne: `id`, `type` (title | narration | image | quote), `narration`, `claimIds`, `visual`, `visualBrief`, `visualKeywords`.
- Gerçek olarak söylenen her cümle bir `claimIds`'e bağlı. Bağlam cümleleri bağsız olabilir (uyarı verir, sorun değil).
- Görsel türleri: `image` (NASA/LoC), `map` (Natural Earth; rotalar [boylam, enlem], `view`→`viewEnd` kamera),
  `stat` (büyük rakam, `from` ile üstü çizili eski değer, `background` görsel), `color`.
- 1 başlık kartı (sahne 4 civarı, `durationInSeconds: 5`) + kapanış kartı "HIDDEN SYSTEMS".
- `shorts[]`: kanca ve en çarpıcı rakam bölümlerinden 2 Short.
- Doğrula: `npm run hs -- script <slug>` → **✗ hata olmamalı**.

## 3. Seslendirme
```bash
npm run hs -- voice <slug> --dry-run   # karakter sayısı ≈ kredi (Starter: 40.000/ay; bir bölüm ≈ 2.500–6.000)
npm run hs -- voice <slug>
```
- Starter planı `mp3_44100_128` ile sınırlı (192 kbps 403 verir — kodda ayarlı).
- Metin değişirse yalnızca o sahne yeniden üretilir (önbellek).

## 4. Görseller (öncelik: NASA → Library of Congress → kod ile harita/rakam kartı)
```bash
npm run hs -- assets search <slug> --scene s07 --source nasa --query "Suez Canal"
npm run hs -- assets add <slug> --scene s07 --source nasa --pick 2 --depicts "Ne gösterdiği (dürüst)" --assign
npm run hs -- assets search <slug> --scene s08 --source loc --query "Suez Canal"   # yavaş; 503/zaman aşımında tekrar dene
```
- NASA'da bir id'yi doğrudan `--query <nasa_id>` ile arayabilirsin. `images-api.nasa.gov/search?q=...` ile önce tara.
- LoC aramaları kitap sayfası döndürebilir; "photo" çağrışımlı sorgular kullan. Hak durumu `add` sırasında
  otomatik doğrulanır ("No known restrictions" değilse eklenmez).
- Marka logosu/tanınabilir kişi içeren görseli kapakta kullanma. Çizim/illüstrasyonsa `depicts`'te belirt.
- Kontrol: `npm run hs -- visuals <slug>` → "Tüm sahnelerin brifi ve lisanslı görseli var".
- Harita/rakam karelerini render'dan önce kontrol et:
  `npx remotion still src/index.ts Main /tmp/x.png --frame=N --public-dir=projects/<slug> --browser-executable=$B --scale=0.5`

## 5. Render + kalite kontrol
```bash
npm run hs -- render <slug>     # ~7 dk video ≈ 40 dk render — arka planda çalıştır
npm run hs -- shorts <slug>     # isteğe bağlı
```
- QC: çözünürlük, FPS, süre, ses, sessizlik, altyazı → **GEÇTİ** olmalı. Birkaç kareyi gözle kontrol et.

## 6. Yükleme paketi (`out/<slug>/`)
```bash
# 1080p yükleme dosyası (~110 MB; film greni nedeniyle crf 25)
ffmpeg -i main.mp4 -c:v libx264 -preset slow -crf 25 -c:a aac -b:a 192k -movflags +faststart upload-1080p-small.mp4
# 720p önizleme (~30 MB)
ffmpeg -i main.mp4 -c:v libx264 -crf 27 -vf scale=1280:-2 -c:a aac -b:a 128k -movflags +faststart preview-720p.mp4
```
- **Kapak:** `Thumbnail` still'i — en fazla 3 kısa satır, *yıldızlı* kelime kırmızı, tek odak noktası, başlığı tekrar etmez.
  2–3 varyant üret, karşılaştır, en iyisini `thumbnail.png` olarak kaydet:
  `npx remotion still src/index.ts Thumbnail out.png --public-dir=projects/<slug> --browser-executable=$B --props='{...}'`
- **Başlık:** ≤60 karakter, merak boşluğu; 1 ana + 2 yedek öner.
- **Açıklama** (`youtube-description.txt`, **≤5.000 karakter**): 2 giriş paragrafı, CHAPTERS (zaman damgaları
  timeline'dan; 0:00 ile başlamalı), SOURCES (`credits.txt`), görseller tek satır özet, "Narration: ElevenLabs (AI voice)",
  "NASA does not endorse this video." (NASA görseli varsa), 3–4 hashtag.
- **Sabit yorum:** izleyiciye sonraki bölümü soran tek cümle.
- `script.md`: senaryodan okunur metin (sahne id + görsel türü + anlatım) ve en altta kaynak listesi.
- Kullanıcıya gönder (SendUserFile): `upload-1080p-small.mp4`, `thumbnail.png`, `youtube-description.txt`, `script.md`.

## Yazım kuralları (2 Aralık 2026 öz-değerlendirmesinden)
- **Uzun videolar da sürprizle açılır.** İlk 10 saniyede olayın en çarpıcı anı ya da çelişkisi; bağlam (tarih, yer) sonra gelir.
  Kötü: "On the afternoon of April the fourteenth, 1935, …"  İyi: "At four in the afternoon, the sun went out over Oklahoma."
- **Yasak kalıplar** (kanal genelinde tekrar ediyordu; YouTube'un seri üretim kuralı tekrar eden şablonlara bakar):
  "So here's the question", "Remember the question from the start?", "Tell us in the comments", "Which brings us",
  "Here's the hidden part", "The hidden system isn't X. It's Y." Her video kendi soru ve kapanış cümlesini bulur.
- **Açılış, soru ve kapanış yapısı videodan videoya değişir:** soru ile, sahne ile, rakamla ya da alıntıyla açılabilir.
  Kapanış bazen soru, bazen tek cümlelik sonuç, bazen bir sonraki bölüme köprü.
- **Short'a kesilecek sahneler bağımsız açılır.** "So", "Then", "That day", "Which…" gibi önceki sahneye dayanan
  kelimelerle başlayan sahne Short'un ilk sahnesi olamaz; gerekirse `trimStart` ile ilk cümle atlanır.
- **Görsel tempo:** Bir görsel ~6 saniyeden uzun ekranda kalmaz; uzun sahnelerde `visual.more` ile 2–3 görsel kullanılır.
  Rakam kartı oranı %20'yi geçmez.
- **Uzunluk:** Uzun video ~8 dk (~1.150 kelime). Kredi oranı ~0,55 kredi/karakter (`docs/kanal-plani.md`).

## Ses ve son aşama (master)
```bash
npm run hs -- master <slug>          # main-master.mp4 + shorts/<id>-master.mp4
```
- Müzik kodla üretilir (lisans yok): `sound.music` = `documentary` (Kanal 1) | `curious` (Kanal 2) | `none`.
- Efektler: rakam kartı → hit, harita → whoosh (otomatik); sahneye `sfx: "wind" | "rumble"` eklenebilir, `"none"` kapatır.
- Ses −14 LUFS'a (YouTube hedefi) normalleştirilir. **Yüklenecek dosya her zaman `*-master.mp4`.**
- Short'larda sahne sonu sessizliği kısaltmak için segmentlere `trimEnd: 0.35` verilir.
- Ana videonun son sahnesi 20 sn'lik bitiş kartıdır (YouTube bitiş ekranı öğeleri için).

## 7. Kayıt
- Her mantıksal adımı ayrı commit et ve push et (`out/` git dışında; mp3'ler commit edilir, yeniden üretmek kredi harcar).
- Bitince kullanıcıya: süre, harcanan kredi, QC sonucu, bilinen eksikler (ör. olayın kendi fotoğrafı yoksa) raporla.

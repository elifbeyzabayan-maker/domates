# Hidden Systems — Claude Code talimatları

Belgesel tarzı YouTube kanalı için Remotion + TypeScript video üretim hattı. Ayrıntılar: README.md.

**Yeni bölüm üretirken önce `docs/episode-workflow.md`'yi oku ve adım adım uygula.**

## Komutlar
- `npm run typecheck` ve `npm test` — her değişiklikten sonra çalıştır.
- `npm run test:render` — render hattını 10 sn'lik test videosuyla doğrular.
- `npm run hs -- <research|script|voice|render|shorts|qc|status|studio> <slug>`

## Mimari kuralları
- `projects/<slug>/scenario.json` tek doğruluk kaynağıdır. Ana video ve Shorts aynı senaryodan üretilir;
  Shorts'a özel içerik eklenmez, yalnızca `shorts[]` içinde seçim/kırpma/düzen tanımlanır.
- Şemalar `src/schema/` altında (Zod). Şema değişirse hem CLI doğrulaması hem Remotion bileşenleri güncellenmeli.
- Sahne bileşenleri formattan bağımsızdır; yatay/dikey fark yalnızca `SceneView`'in `layout` prop'u ile.
- Süre hesabı yalnızca `src/lib/timing.ts`, altyazı bölme yalnızca `src/lib/captions.ts` içinde yapılır
  (CLI'daki .srt ve QC aynı fonksiyonları kullanır — ekrandaki altyazı ile .srt birebir aynı kalmalı).
- `src/` altındaki kod tarayıcıda çalışır: Node modülleri (`fs`, `path`, `crypto`) import etme.

## İçerik kuralları (asla gevşetme)
- Senaryoda gerçek olarak sunulan her bilgi `claimIds` ile `research/claims.json`'daki bir iddiaya,
  o iddia da `research/sources.json`'daki kaynaklara bağlı olmalı.
- `unverified` iddialar senaryoda kullanılamaz; `disputed` olanlar temkinli dille anlatılır.
- Kaynak, tarih veya iddia uydurma. Bilinmiyorsa `unverified` bırak ya da kullanıcıya sor.
- Her görsel `assets/manifest.json`'da lisansıyla kayıtlı olmalı. Lisansı bilinmeyen görsel kullanma.
- Görseller sahnenin konusuna göre seçilir: önce anlatımdan `visualBrief` yaz, sonra buna uyan görseli bul;
  manifestteki `depicts` görselin gerçekte ne gösterdiğini dürüstçe anlatmalı. Konuyla ilgisiz "dolgu" görsel kullanma.
- Görsel bulmak için `assets search/add` kullan. Öncelik kamu malı kaynaklar: NASA (varsayılan), sonra Library of Congress.
  Pexels ve Wikimedia Commons kullanıcı istemedikçe kullanılmaz. Commons'ta yalnızca ticari kullanıma
  uygun lisanslar kabul edilir; `add` sonrası `depicts`'i görsele bakarak doğrula, kısıtlama uyarılarını kullanıcıya bildir.
- Anlatım, kullanılan araçlar/sağlayıcılar hakkında doğru olmalı (ör. ses eSpeak NG ile üretildiyse "Fish Audio" deme).

## Maliyet
- Seslendirme sağlayıcıları: `kokoro` (ücretsiz, yerel, açık kaynak Kokoro-82M, Apache 2.0; kurulum `bash scripts/setup-kokoro.sh`,
  model `.kokoro/` altında, git'e girmez; kullanıcının seçtiği ses `bm_george`), `elevenlabs` (Starter abonelik, 40.000 kredi/ay),
  `espeak` (ücretsiz, yerel, robotik) ve `fish-audio` (ücretli, doğrulanmadı).
- Kokoro doğallık katmanı: Python paketi `humanizer/` (ayrıntı `docs/humanizer.md`). Prosodi planı (`prosody.py`) →
  sentez (`engines.py`: `KOKOROTTS_URL` tanımlıysa Hangry kokoroTTS sunucusu + SSML, yoksa yerel kokoro-onnx) →
  son işleme (`postprocess.py`: sessizlik, hafif ses şekillendirme, EQ/sıkıştırma, -16 LUFS, true peak ≤ -1.5) → QC (`qc.py`).
  Her sahnenin işi `out/<slug>/voice-jobs/<sahne>/` altında: `original.wav` ve `processed.wav` ayrı saklanır.
  `scenario.voice.humanize`: `{enabled, engine: auto|hangry|local, breaths}`. Humanizer kullanılan sahnelerde `sound.voiceFx: "none"`
  olmalı (aksi halde EQ/sıkıştırma iki kez uygulanır). **Kullanıcının seçimi (9 Aralık 2026): `humanize.enabled: false`** —
  sahne tek istekte, plansız okunur; yalnızca ses seviyesi eşitlenir (karşılaştırmadaki "1" numaralı örnek). Testler: `.kokoro/venv/bin/python -m pytest humanizer/tests -q`.
- Sağlayıcı kodları: `cli/lib/kokoro.ts`, `cli/lib/elevenlabs.ts`, `cli/lib/espeak.ts`, `cli/lib/fish-audio.ts`;
  sağlayıcı seçimi ve önbellek özeti `cli/lib/voice-hash.ts`.
- Fish Audio ücretlidir. `voice` önce `--dry-run` ile çalıştırılabilir; `--force` yalnızca gerektiğinde.
- `.env` asla commit edilmez.

## Tasarım
- Yazı tipleri `src/theme/fonts.ts` içinde yüklenir (@fontsource, Türkçe için latin-ext dahil). Yeni ağırlık/stil
  kullanacaksan oraya ekle; yoksa tarayıcı yedek yazı tipine düşer.
- Altyazılar varsayılan altta; Shorts'ta alttaki %20 YouTube arayüzü için boş bırakılır (`Captions.tsx`).

## Yeni stil özellikleri (Aralık 2026)
- `visual.kind: "document"`: gazete/belge sayfası; kamera `from`→`to` bölgesine kayar, `highlights` satırları vurgulanır.
  Chronicling America sayfaları için koordinatlar ALTO XML'den çıkarılır (`docs/kanal-stratejisi.md`, `docs/ses-dogallik.md`).
- `scenario.look`: `grade` (sepia/cool), `transition` (cut = kararma yok), `captions` (off = ana videoda gömülü altyazı yok;
  Shorts'ta her zaman açık).
- `sound.musicFile` (+ `musicStartSeconds`, `muteMusicScenes`, `voiceFx: "natural"`); müzik dosyaları manifestte lisanslı
  kayıtlı olmalı (Musopen kamu malı kayıtları). `projects/*/assets/music/` git'e eklenmez.
- Harita: `theme: "paper"` (açık, eski kâğıt görünümü).
- ElevenLabs sesi `with-timestamps` ile üretilir; kelime zamanları `audio/manifest.json` → `words`. Altyazı bu zamanlara oturur,
  Shorts'ta o an söylenen kelime sarı vurgulanır.
- Telif: Chronicling America'dan yalnızca 1930 ve öncesi gazeteler.
- **Render'dan önce zorunlu:** `python3 scripts/doc_text_scan.py <slug>`. Gazete sayfalarında konuyla ilgisiz, dönemin ırkçı/aşağılayıcı
  dilini içeren başka haberler olabiliyor; tarayıcı kameranın gösterdiği bölgedeki OCR satırlarını işaretler. İşaret varsa kamera
  `from`/`to` kadrajı daraltılır (geniş açı da Shorts'ta yakınlaşınca okunur hale gelebilir). OCR gürültülü: kareleri gözle de kontrol et.

## Bilinen sınırlamalar
- Kelime zamanı olmayan eski sesler için altyazı cümle/parça bazında, karakter sayısıyla orantılı dağıtılır.
- Fish Audio istek formatı (`cli/lib/fish-audio.ts`) resmi dokümana karşı henüz doğrulanmadı;
  ilk gerçek API çağrısında kontrol et. Model/adres `.env` ile ayarlanabilir.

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
- Seslendirme sağlayıcıları: `elevenlabs` (üretimde kullanılan; Starter abonelik, 40.000 kredi/ay), `espeak` (ücretsiz,
  yerel, robotik) ve `fish-audio` (ücretli, doğrulanmadı). Kod: `cli/lib/elevenlabs.ts`, `cli/lib/espeak.ts`, `cli/lib/fish-audio.ts`;
  sağlayıcı seçimi ve önbellek özeti `cli/lib/voice-hash.ts`.
- Fish Audio ücretlidir. `voice` önce `--dry-run` ile çalıştırılabilir; `--force` yalnızca gerektiğinde.
- `.env` asla commit edilmez.

## Tasarım
- Yazı tipleri `src/theme/fonts.ts` içinde yüklenir (@fontsource, Türkçe için latin-ext dahil). Yeni ağırlık/stil
  kullanacaksan oraya ekle; yoksa tarayıcı yedek yazı tipine düşer.
- Altyazılar varsayılan altta; Shorts'ta alttaki %20 YouTube arayüzü için boş bırakılır (`Captions.tsx`).

## Bilinen sınırlamalar
- Altyazı zamanlaması kelime düzeyinde hizalanmış değil; cümle/parça bazında, karakter sayısıyla orantılı.
- Fish Audio istek formatı (`cli/lib/fish-audio.ts`) resmi dokümana karşı henüz doğrulanmadı;
  ilk gerçek API çağrısında kontrol et. Model/adres `.env` ile ayarlanabilir.

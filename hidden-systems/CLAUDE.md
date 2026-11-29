# Hidden Systems — Claude Code talimatları

Belgesel tarzı YouTube kanalı için Remotion + TypeScript video üretim hattı. Ayrıntılar: README.md.

## Komutlar
- `npm run typecheck` — her değişiklikten sonra çalıştır.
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

## Maliyet
- Seslendirme sağlayıcıları: `espeak` (ücretsiz, yerel, robotik) ve `fish-audio` (ücretli). Kod: `cli/lib/espeak.ts`, `cli/lib/fish-audio.ts`;
  sağlayıcı seçimi ve önbellek özeti `cli/lib/voice-hash.ts`.
- Fish Audio ücretlidir. `voice` önce `--dry-run` ile çalıştırılabilir; `--force` yalnızca gerektiğinde.
- `.env` asla commit edilmez.

## Bilinen sınırlamalar
- Altyazı zamanlaması kelime düzeyinde hizalanmış değil; cümle/parça bazında, karakter sayısıyla orantılı.
- Fish Audio istek formatı (`cli/lib/fish-audio.ts`) resmi dokümana karşı henüz doğrulanmadı;
  ilk gerçek API çağrısında kontrol et. Model/adres `.env` ile ayarlanabilir.

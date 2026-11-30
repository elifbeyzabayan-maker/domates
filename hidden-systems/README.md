# Hidden Systems — Video Üretim Hattı

Hidden Systems belgesel YouTube kanalı için Remotion + TypeScript tabanlı üretim altyapısı.
Tek bir senaryo JSON'undan hem 1920x1080 ana video hem de 1080x1920 Shorts üretilir.

## Kurulum

```bash
cd hidden-systems
bash scripts/setup.sh  # npm ci + eSpeak NG + .env + testler + 10 sn test render
```

Elle kurulum: `npm install`, `cp .env.example .env`, `npm test`, `npm run test:render`.
Fish Audio kullanılacaksa `.env` içine `FISH_AUDIO_API_KEY` ve `FISH_AUDIO_VOICE_ID` girin.

Remotion ilk render'da kendi Chrome Headless Shell'ini indirir. Ağ kısıtlıysa
`.env` içinde `REMOTION_BROWSER_EXECUTABLE` ile mevcut bir Chromium yolunu verin.

## Seslendirme sağlayıcıları

`scenario.json` içindeki `voice.provider` ile seçilir:

| Sağlayıcı | Maliyet | Kalite | Gereksinim |
|---|---|---|---|
| `espeak` (eSpeak NG) | Ücretsiz, yerel | Robotik — taslak/deneme için | `apt-get install espeak-ng` (macOS: `brew install espeak-ng`) |
| `fish-audio` | Ücretli API | Doğal, ses klonlama | `.env`: `FISH_AUDIO_API_KEY`, `FISH_AUDIO_VOICE_ID` |

```jsonc
"voice": {"provider": "espeak", "espeakVoice": "tr+m3", "speed": 0.95}
"voice": {"provider": "fish-audio", "referenceId": "<ses-id>"}
```

Sağlayıcı, ses veya hız değişince ilgili sesler otomatik olarak "güncel değil" sayılır ve `voice` yeniden üretir.

## Üretim akışı

```bash
npm run hs -- research denizalti-kablolari --title "Okyanusun Altındaki İnternet"
#   → research/sources.json, research/claims.json doldurulur
npm run hs -- script denizalti-kablolari     # taslak senaryo + doğrulama
#   → scenario.json düzenlenir, görseller assets/ altına + assets/manifest.json'a
npm run hs -- visuals denizalti-kablolari    # sahne sahne görsel listesi (out/<slug>/shot-list.md)
npm run hs -- voice denizalti-kablolari      # seslendirme (değişmeyen sahneler atlanır)
npm run hs -- render denizalti-kablolari     # ana video + .srt + credits + QC
npm run hs -- shorts denizalti-kablolari     # tüm Shorts + QC
npm run hs -- status                         # tüm projelerin durumu
npm run hs -- studio denizalti-kablolari     # Remotion Studio ile önizleme
```

`--draft` sesi olmayan sahnelerle (sessiz) render'a izin verir. `--force` önbelleği yok sayar.

## Kurallar (CLI bunları zorunlu kılar)

| Kural | Nasıl |
|---|---|
| Kaynak doğrulama | `sources.json`: her kaynakta URL, yayın tarihi (`YYYY[-MM[-DD]]` veya `"undated"` → uyarı), erişim tarihi, tür |
| İçerik doğruluğu | Sahneler `claimIds` ile `claims.json`'a bağlanır. `unverified` iddia veya kaynağı olmayan iddia → hata; `disputed` → uyarı; iddiasız anlatım → uyarı |
| Görsel seçimi | Anlatımlı her sahnede `visualBrief` (ekranda ne görünmeli) yazılır; her görselin manifestte `depicts` (gerçekte ne gösteriyor) alanı zorunlu. `visuals` ikisini yan yana listeler, eksikleri uyarır |
| Görsel lisansları | Kullanılan her görsel `assets/manifest.json`'da olmalı; lisansa göre `sourceUrl`/atıf zorunlu. Render `credits.txt` üretir |
| Tekrar üretim | Ses: metin + sağlayıcı + ses + model/sürüm + hız özeti (`audio/manifest.json`). Render: props + dosya özetleri + `src/` kodu (`out/<slug>/render-cache.json`) |
| Kalite kontrol | Her render sonrası: çözünürlük, FPS, süre (±0,5 sn), ses kanalı, anlatım sırasında >1,5 sn sessizlik, altyazı kapsaması → `qc-*.json` |

Not: Doğruluk kontrolü iddia ↔ kaynak bağını zorunlu kılar; iddianın kendisinin doğru olduğunu
insan editör kontrol etmelidir.

## Klasör yapısı

```
src/                Remotion (kompozisyonlar, sahneler, bileşenler, şema)
  schema/           Zod şemaları: scenario, research, assets, audio
  compositions/     Main (1920x1080), Short (1080x1920), Test (10 sn)
  scenes/           SceneView + başlık / alıntı / lower-third
  components/       Visual (Ken Burns, odak noktası), Captions, FilmOverlay
  lib/              timing (süre hesabı), captions (altyazı bölme + SRT)
cli/                Komutlar ve yardımcılar (Fish Audio, QC, render önbelleği)
projects/<slug>/    research/ · scenario.json · audio/ · assets/{images,video,animations}
out/<slug>/         main.mp4 · main.srt · credits.txt · qc-main.json · shorts/
```

## Senaryo: içerik ve kurgu ayrımı

- `scenes[]` içeriktir: anlatım, görsel, ekrandaki metin, iddialar.
- `shorts[]` kurgudur: hangi sahneler, ne kadar kırpılacak (`trimStart`/`trimEnd`), dikey düzen
  (`center-crop` | `split` | `text-focus`), altyazı konumu, sahne başına odak noktası (`focus`), kanca cümlesi (`hook`).

Sahne süresi: ses varsa ses süresi + 0,5 sn; yoksa `durationInSeconds`; o da yoksa metinden tahmin.

Örnek: `projects/example/`.

## Görsel kaynakları (Pexels, Wikimedia Commons, NASA, Library of Congress)

```bash
npm run hs -- assets search <slug> --scene s03 --source pexels --kind video   # adaylar
npm run hs -- assets search <slug> --scene s03 --source commons --query "Suez Canal map"
npm run hs -- assets add <slug> --scene s03 --source commons --pick 2 --depicts "…" --assign
npm run hs -- assets library   # tüm projelerin telif tablosu → out/asset-library.csv
```

**Öncelik: kamu malı kaynaklar.** Varsayılan kaynak NASA; sonra Library of Congress. Pexels ve Wikimedia
Commons kodda duruyor ama şu an kullanılmıyor (Pexels: anahtar öneki sorunu; Wikimedia: bulut IP'sinde indirme sınırlaması).

| Kaynak | İçerik | Anahtar | Lisans |
|---|---|---|---|
| Pexels | Güncel fotoğraf + video | `PEXELS_API_KEY` (ücretsiz) | Pexels License — atıf zorunlu değil |
| Wikimedia Commons | Tarihî fotoğraf, harita, kamu malı arşiv | Gerekmez (`WIKIMEDIA_CONTACT` zorunlu) | Yalnızca PD, CC0, CC BY, CC BY-SA kabul edilir; NC/ND elenir |
| NASA (`--source nasa`) | Uydu/uzay görüntüleri, Dünya gözlemi | Gerekmez | Kamu malı; NASA logosu ve onay iması yasak; © içeren açıklamalar elenir |
| Library of Congress (`--source loc`) | Tarihî fotoğraflar, sanayi, şehirler | Gerekmez (yavaş olabilir) | `add` sırasında öğe sayfasından hak durumu okunur; yalnızca "No known restrictions" kabul edilir. Çoğu görsel ≤1024 px |

`add` dosyayı indirir ve `assets/manifest.json`'a kaynak URL, yazar, lisans, atıf metni, indirme tarihi ve
varsa kısıtlamaları (ör. ticari marka, kişilik hakkı) yazar. `depicts` kaynağın açıklamasından gelir —
görsele bakıp `--depicts` ile doğrulayın. Tanınabilir kişi/marka içeren görüntülerde ek izin gerekebilir.

## Tipografi ve altyazı

- Yazı tipleri projeyle gelir (Inter, Playfair Display — OFL-1.1, `@fontsource`); render her makinede aynı görünür.
- Altyazılar varsayılan olarak alttadır. Shorts'ta YouTube arayüzünün kapladığı alttaki %20'nin üstünde kalır.

## Lisans notu

Remotion bireyler ve en fazla 3 çalışanlı şirketler için ücretsizdir; daha büyük ekipler şirket lisansı almalıdır.

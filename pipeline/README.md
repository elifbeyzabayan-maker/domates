# Video üretim hattı

Senaryo (`content/scripts/*.json`) → ElevenLabs Türkçe seslendirme (kelime zamanlamalı) → Wikimedia Commons arşiv görselleri (Ken Burns efekti) → altyazılı 1080p MP4 + 1280x720 kapak + görsel kaynakça.

```bash
python3 pipeline/make_video.py --preview content/scripts/01_bolivya.json  # sadece görselleri seç, output/<slug>/preview.jpg'ye bak
python3 pipeline/make_video.py content/scripts/01_bolivya.json            # videoyu üret
python3 pipeline/make_video.py --thumb content/scripts/01_bolivya.json    # sadece kapağı yeniden üret
```

- Yanlış görsel çıkarsa sahnenin `image` alanına başka arama terimleri (liste) veya tam dosya adı (`"File:..."`) yazın, `--preview` ile tekrar bakın.
- Seslendirme ve görseller `output/<slug>/work/` altında önbelleğe alınır; metni değişmeyen sahne için tekrar kredi harcanmaz.
- Commons görsellerinin çoğu CC BY-SA: `output/<slug>/credits.md` içeriğini YouTube açıklamasına eklemek lisans gereğidir.

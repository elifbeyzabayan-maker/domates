# Sesi doğal yapmak — araştırma, denemeler, karar listesi

*7 Aralık 2026*

## 1. Bulgular (kaynaklı)

1. **Metin, konuşulacak gibi yazılmalı.** Kısa satırlar, tek nefeste söylenebilen cümleler, "…" ile duraklama. Yoğun paragraf düz okunur.
   ([Picassoia](https://blog.picassoia.com/elevenlabs-v3-best-practices-settings-tags-voice-choice-fixing-odd-results), [Quest Studio](https://queststudio.io/blog/eleven-v3-voice-audio-tags-guide))
2. **Ses etiketleri ölçülü kullanılmalı.** v3/v4 SSML `<break>` desteklemiyor; duraklama noktalama ve `[pause]` ile yapılıyor. Belgeselde paragraf başına en fazla bir etiket öneriliyor; etiketi çok kullanınca okuma "titrek" çıkıyor. Etiket, etkileyeceği cümlenin hemen önüne konmalı.
   ([ElevenLabs](https://elevenlabs.io/blog/eleven-v3-situational-awareness), [Blur Studio](https://www.blurstudio.ai/knowledge/elevenlabs-audio-tags-and-v3), [Zoice](https://zoice.com/blog/elevenlabs-audio-tags))
3. **Ses işleme hafif olmalı.**
   - Ağır sıkıştırma ve gürültü azaltma kullanılmamalı.
   - EQ: 200–300 Hz'te hafif sıcaklık, 2–4 kHz'te hafif kesim (genizden gelen sert ton), 5–8 kHz'te "s" seslerini yumuşatma.
   - Sıkıştırma 3:1 civarında.
   - Çok kısa bir oda yankısı (~0,2 sn) ve konuşmanın çok altında bir oda sesi.
   ([DEV](https://dev.to/ezinne_anne/why-your-ai-voiceovers-sounds-robotic-and-how-to-fix-them-4ga3), [Recharm](https://www.recharm.com/blog/how-to-make-elevenlabs-sound-human-in-2026), [Melodia](https://aimelodia.live/blog/mixing-ai-vocals-for-realism))
4. **Insan performansı (Voice Changer).** Metni kendin okursun; ElevenLabs vurgunu ve tonunu koruyarak sesi anlatıcı sesine çevirir. Tek dosya en fazla 5 dakika. Düz okunan kayıt düz çıkar.
   ([ElevenLabs Docs](https://elevenlabs.io/docs/eleven-creative/playground/voice-changer), [Genlovers](https://genlovers.com/guides/how-to-use-elevenlabs-voice-changer))

## 2. Yaptığım denemeler

| Deneme | Sonuç | Dosya |
|---|---|---|
| Aynı Titanic paragrafı 5 sesle (v4, stability 0.4) | Kullanıma hazır; hangisinin daha insan gibi olduğunu sen seç | `ses-denemesi/latedition-*.mp3` |
| 8 belgesel anlatıcısının ücretsiz önizlemeleri | Paylaşılan sesler API'den doğrudan kullanılabiliyor (hesaba ekleme gerekmiyor) | `ses-denemesi/onizleme-*.mp3` |
| Ses işleme zinciri (EQ + "s" yumuşatma + sıkıştırma + oda) | Önce/sonra örneği | `ses-denemesi/once-sonra-adrian.mp3` |
| **Zaman damgalı üretim** (`with-timestamps`) | **Çalışıyor:** her kelimenin başlangıç ve bitiş saniyesi geliyor | — |

**Zaman damgalı üretim neden önemli?**
- **Doğal akış:** Şu an her sahne ayrı üretiliyor; bu yüzden cümleler arası tonlama kopuk. Yeni yöntemle bir bölümün tamamı tek seferde okunur, sahnelere kelime zamanlarından bölünür.
- **Kelime düzeyinde altyazı:** Altyazı tam o kelime söylenirken görünür. Short'larda kelime kelime ilerleyen altyazı mümkün olur.
- **Bilinen sınırlama çözülür:** CLAUDE.md'deki "altyazı kelime düzeyinde hizalı değil" maddesi kapanır.

## 3. Öneri (sırasıyla)

1. **Ses seçimi:** 5 örneği dinleyip birini seç. Adaylar: David (Documentary), Michael Dan (British Documentary), Adrian (Cinematic History), Christian (Warm), mevcut Brian.
2. **Metin stili:** Senaryolar konuşma ritmine göre yazılsın; kurallar aşağıda.
3. **Bölüm bölüm, zaman damgalı üretim:** Üretim hattına eklenecek (sonraki görevim).
4. **Ses işleme zinciri:** Master adımına "natural" ayarı olarak eklenecek.
5. **İleride:** Kanal büyürse kendi okuman ve Voice Changer ya da gerçek bir anlatıcı.

## 4. Metin stili kuralları (senaryolar için)
- Cümle başına en fazla ~20 kelime. Uzun cümleyi ikiye böl.
- Rakamları yazıyla yaz ("twenty-five million"). Tarihler konuşulduğu gibi yazılır ("April the fifteenth").
- Sahne geçişlerinde "…" kullan; her paragrafta en fazla bir.
- Duygu etiketi paragraf başına en fazla bir; çoğu paragrafta hiç olmasın.
- Soru cümleleri ritmi kırar; her 30–40 saniyede bir kullan.
- Kısaltma kullanılabilir ("it's", "didn't"): konuşma dili.

## 5. Kendime verdiğim sonraki görevler
1. `voice` komutuna bölüm bölüm, zaman damgalı üretim modu (`--chapters`).
2. Altyazıları kelime zamanlarından üretmek (ekrandaki ve `.srt`); Shorts için kelime kelime vurgulu altyazı.
3. Master adımına isteğe bağlı ses işleme zinciri (`sound.voiceFx: "natural"`).
4. 10 senaryoyu metin stili kurallarına göre düzeltmek.
5. Seçilen sesle Titanic senaryosunun 60 saniyelik açılışını üretmek.

## 6. Ücretsiz çözüm: Kokoro (8 Aralık 2026)
- ElevenLabs kredisi bittiği için açık kaynak **Kokoro-82M** (Apache 2.0, ticari kullanım serbest) yerel olarak kuruldu.
  Kullanıcının seçtiği ses: **bm_george** (İngiliz erkek).
- Benzer bir hazır kütüphane var: [pykokoro](https://github.com/holgern/pykokoro). Otomatik duraklama ekliyor, ama modelleri Hugging Face'ten indiriyor ve Hugging Face bu ağda kapalı.
  Bu yüzden aynı fikir kendi kodumuzla yapıldı (ilk sürüm `cli/py/kokoro_narrate.py`; yerini `humanizer/` aldı, bkz. `docs/humanizer.md`).
  - Parça parça üretim: her cümle/ifade ayrı okunur → her biri kendi vurgusunu alır.
  - Duraklamalar noktalamaya göre ve hafif rastgele (tekrarlanabilir) → eşit aralıklı makine ritmi yok.
  - Kısa ifadeler (≤4 kelime) biraz daha yavaş okunur → "And nothing happened." gibi vurucu cümleler oturur.
  - Yıllar konuşma diline çevrilir (1910 → "nineteen ten"; Kokoro aksi halde "nineteen hundred and ten" diyor).
- Hız: 4 dakikalık bölüm ~1,5 dakikada, kredi yok.

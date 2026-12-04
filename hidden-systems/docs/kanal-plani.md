# Kanal planı (Aralık 2026'dan itibaren)

Kullanıcının kararı (1 Aralık 2026). Yeni oturumlar bu planı ve `episode-workflow.md`'yi birlikte uygular.

## İki kanal

| | Kanal 1: Hidden Systems | Kanal 2: Ekonomi ve davranış |
|---|---|---|
| Konu | Tarihi dönüm noktaları: isimli tek bir olay + arkasındaki gizli sistem | Günlük hayatın gizli kuralları: fiyatlar, teşvikler, davranış deneyleri |
| Konu havuzu | "100 Dönüm Noktası" listesi (★ 20 öncelikli) | Kreş cezası, kahve/kira, öğretmen hilesi, Bell, gübre (v2 Short'lar hazır) |
| Ses | ElevenLabs Brian (`nPczCjzI2devNBz1zQrb`), `eleven_v4` | ElevenLabs **Chris** (`iP95p4xoKVk53GoZ742B`), `eleven_v4` — kullanıcı seçti (2 Aralık 2026) |
| Dil | İngilizce | İngilizce |
| Müzik (`sound.music`) | `documentary` | `curious` |

İki kanal aynı görünmemeli (YouTube "inauthentic content" kuralı kanal düzeyinde): farklı ses, farklı açılış kalıbı, farklı başlık dili.

## Tempo (kanal başına, aylık)
- **4 uzun video**, ~10 dk (~1.400 kelime, ~8.000 karakter), haftada 1.
- **15 Short** (iki günde bir), 30–40 sn. Mümkün olanlar uzun videonun senaryosundan `shorts[]` ile kesilir (ek ses kredisi yok).

## Kredi bütçesi (ElevenLabs Starter, 40.000/ay)
- Ölçülen: Animal Farm (7,5 dk, 6.014 karakter) = 2.407 kredi; Dust Bowl (7:51, 6.539 karakter) ≈ 3.600 kredi
  (sayaç geç güncellendi; gerçek oran ~0,55 kredi/karakter). Tahminlerde **~0,55 kredi/karakter** kullan.
- 8 dk uzun video ≈ 3.600 kredi; 10 dk ≈ 4.500 kredi. Short (v2, ~450 karakter) ≈ 250 kredi; uzun videodan kesilen Short = 0.
- Plan (8 dk uzun videolarla): 2 kanal × 4 × 3.600 ≈ **28.800 kredi/ay**; Short'lar uzun videolardan kesilir.
  10 dk'lık videolarla 2 kanal × 4 × 4.500 = 36.000 → yedek kalmaz; bu yüzden hedef uzunluk 8 dk.
- Kullanıcı bu aylık bütçeyi onayladı. Bütçe dışı her harcama (ses denemesi, yeniden seslendirme, ek video) için **önce tutar söylenir, onay beklenir**.
- Her partiden sonra harcanan krediyi ve kalan kotayı raporla.

## Üretim ve yükleme
- Üretim haftalık partiler hâlinde: 1 uzun video + o haftanın Short'ları.
- Yükleme kullanıcıda: YouTube Studio'nun zamanlama özelliğiyle iki günde bir Short ve haftada bir uzun video planlanır.
- Shorts'a müzik kullanıcı tarafından YouTube ses kütüphanesinden eklenir.

## Görsel kaynaklar (kullanıcı onayı, 3 Aralık 2026)
- **Pexels stok videoları iki kanalda da kullanılabilir** (ücretsiz, ticari kullanıma uygun). Arşiv fotoğraflarının yanında
  hareket için kullanılır; manifestte `depicts` "modern stok görüntü" olarak dürüstçe yazılır, tarih kanalında açıklamada
  "temsilî görüntü" notu bulunur. Kamu malı arşiv filmleri (ör. ABD hükümeti filmleri) önceliklidir.

## Tarih kanalı (Kanal 1) ek kuralları
- Yalnızca kaynaklı bilgi; komplo teorileri gerçek gibi anlatılmaz, tartışmalı noktalar "tartışmalı" diye sunulur.
- Şiddet görüntüsü yok. Gerçek olayların yapay zekâyla üretilmiş gerçekçi canlandırması yok.
- Telifli görüntü yok (ör. Zapruder filmi, ajans fotoğrafları). Kamu malı arşiv (LoC, NASA, ABD hükümeti fotoğrafları), harita ve diyagram.

## Kanal 3: Biyografi — "ONE LIFE" (çalışma adı) — 3 Aralık 2026
- **Konu:** Dünyayı en çok etkileyen insanların hayatı. Adı bilinen ama hayatı pek anlatılmamış, orta düzeyde ünlü kişiler
  (çok popüler de çok bilinmeyen de değil). İlk bölüm: Alfred Nobel (`projects/alfred-nobel`).
- **Ses:** ElevenLabs **Daniel** (`onwK4e9ZLuTAKqWW03F9`, İngiliz aksanı, resmi anlatıcı), `eleven_v4`. **Dil:** İngilizce.
- **Stil:** Kanal 1/2'deki yeni stil (geçişler, kamera hareketi, sayan rakamlar) + hareketli arşiv filmi.
- **Kanal adı:** `scenario.json` → `"brand"` alanı (başlık kartı, bitiş kartı ve kapaktaki `tag`). Kesin ad kullanıcıdan bekleniyor.
- **Görsel kaynaklar (kullanıcı onayı):** Pexels yerine **Internet Archive** (`--source archive`, yalnızca Public Domain Mark/CC0)
  ve **Wikimedia Commons** (kişilerin gerçek kamu malı fotoğrafları). Commons iletişim adresi: depo URL'si (kullanıcı onayladı).
  Ağ: `*.archive.org` (indirme sunucuları) ve `archive.org` (arama/metadata) ikisi birden izinli olmalı.
- **Kredi:** Kullanıcı önce yalnızca ilk videoyu onayladı; sonraki bölümler için bütçe kararı bekleniyor.

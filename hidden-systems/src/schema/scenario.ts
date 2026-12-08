import {z} from 'zod';

/**
 * Senaryo şeması — tek doğruluk kaynağı.
 * `scenes` içeriği (anlatım, görsel, iddialar), `shorts` ise dikey kurguyu tanımlar.
 * Hem CLI (doğrulama) hem Remotion (props) bu şemayı kullanır.
 */

const id = z.string().regex(/^[a-z0-9][a-z0-9-]*$/, 'Yalnızca küçük harf, rakam ve "-" kullanın');

/** Görselin kadrajda kalması gereken nokta (0–1 arası, sol-üst = 0,0). */
export const focusSchema = z.object({
  x: z.number().min(0).max(1),
  y: z.number().min(0).max(1),
});

/** [boylam, enlem] */
const lonLat = z.tuple([z.number().min(-180).max(180), z.number().min(-90).max(90)]);

export const motionSchema = z.enum(['zoom-in', 'zoom-out', 'pan-left', 'pan-right', 'none']);

export const visualSchema = z.discriminatedUnion('kind', [
  z.object({
    kind: z.literal('image'),
    /** Proje klasörüne göre yol, ör. "assets/images/cable.jpg" */
    src: z.string().min(1),
    /**
     * Aynı sahnede sırayla gösterilecek ek görseller (en fazla 4). Sahne süresi eşit bölünür,
     * görseller arası yumuşak geçiş yapılır. Her biri manifestte lisansıyla kayıtlı olmalı.
     */
    more: z.array(z.string().min(1)).max(4).optional(),
    motion: motionSchema.optional(),
    focus: focusSchema.optional(),
  }),
  z.object({
    kind: z.literal('video'),
    src: z.string().min(1),
    /** Klibin kaçıncı saniyeden başlayacağı */
    startAtSeconds: z.number().min(0).optional(),
    focus: focusSchema.optional(),
  }),
  z.object({
    kind: z.literal('color'),
    color: z.string().optional(),
  }),
  /** Animasyonlu dünya haritası (Natural Earth, kamu malı). Koordinatlar [boylam, enlem]. */
  z.object({
    kind: z.literal('map'),
    /** dark: koyu (varsayılan) · paper: eski kâğıt harita görünümü (sepya tonla uyumlu) */
    theme: z.enum(['dark', 'paper']).optional(),
    /** Kameranın baktığı nokta ve yakınlık (1 = tüm dünya). Başlangıç → bitiş arası yavaşça geçilir. */
    view: z.object({center: lonLat, zoom: z.number().min(1).max(40)}).optional(),
    viewEnd: z.object({center: lonLat, zoom: z.number().min(1).max(40)}).optional(),
    routes: z
      .array(
        z.object({
          points: z.array(lonLat).min(2),
          color: z.enum(['accent', 'alert', 'muted']).optional(),
          /** Sahne süresinin hangi oranında çizilmeye başlasın/bitsin (0–1) */
          drawFrom: z.number().min(0).max(1).optional(),
          drawTo: z.number().min(0).max(1).optional(),
        }),
      )
      .optional(),
    markers: z
      .array(
        z.object({
          at: lonLat,
          label: z.string().optional(),
          color: z.enum(['accent', 'alert', 'muted']).optional(),
          pulse: z.boolean().optional(),
        }),
      )
      .optional(),
  }),
  /**
   * Belge/gazete sayfası: kamera bir bölgeden (from) diğerine (to) kayar, satırlar fosforlu kalemle vurgulanır.
   * Koordinatlar görsele göre 0–1 (x,y bölgenin merkezi; w kadrajın görseldeki genişliği). aspect = yükseklik/genişlik.
   */
  z.object({
    kind: z.literal('document'),
    src: z.string().min(1),
    aspect: z.number().positive(),
    from: z.object({x: z.number(), y: z.number(), w: z.number().positive()}),
    to: z.object({x: z.number(), y: z.number(), w: z.number().positive()}).optional(),
    highlights: z
      .array(
        z.object({
          x: z.number(),
          y: z.number(),
          w: z.number().positive(),
          h: z.number().positive(),
          /** Sahne süresinin hangi oranında çizilmeye başlasın (0–1) */
          at: z.number().min(0).max(1).default(0.4),
        }),
      )
      .optional(),
  }),
  /** Büyük rakam kartı (ör. "6 DAYS"). İsteğe bağlı karartılmış arka plan görseli. */
  z.object({
    kind: z.literal('stat'),
    value: z.string().min(1),
    /** Önceki değer (üstü çizili gösterilir, ör. "$5.83" → "$0.16") */
    from: z.string().optional(),
    label: z.string().optional(),
    background: z.string().optional(),
  }),
]);

/** Görselin kullandığı tüm dosyalar (lisans kaydı gereken). */
export const visualSrcs = (v: z.infer<typeof visualSchema> | undefined): string[] => {
  if (!v) return [];
  if (v.kind === 'image') return [v.src, ...(v.more ?? [])];
  if (v.kind === 'video' || v.kind === 'document') return [v.src];
  if (v.kind === 'stat') return v.background ? [v.background] : [];
  return [];
};

/** Görselin ana dosyası (lisans kaydı gereken), yoksa undefined. */
export const visualSrc = (v: z.infer<typeof visualSchema> | undefined): string | undefined => {
  if (!v) return undefined;
  if (v.kind === 'image' || v.kind === 'video' || v.kind === 'document') return v.src;
  if (v.kind === 'stat') return v.background;
  return undefined;
};

export const sceneSchema = z.object({
  id,
  type: z.enum(['title', 'narration', 'image', 'quote']),
  /** Seslendirilecek metin. */
  narration: z.string().trim().min(1).optional(),
  /** Ses yoksa kullanılacak süre. Ses varsa sesin süresi esas alınır. */
  durationInSeconds: z.number().positive().optional(),
  visual: visualSchema.optional(),
  /**
   * Görsel brif: bu sahnede ekranda NE görünmeli? Anlatımın konusundan türetilir
   * (ör. "Okyanus tabanına kablo döşeyen gemi"). Görsel seçimi buna göre yapılır.
   */
  visualBrief: z.string().optional(),
  /** Görsel ararken kullanılacak anahtar kelimeler (Türkçe ve İngilizce). */
  visualKeywords: z.array(z.string()).optional(),
  /** Ekranda görünen metin (başlık, alıntı, lower-third). */
  onScreenText: z.string().optional(),
  /** quote tipi için alıntı sahibi. */
  attribution: z.string().optional(),
  /** Bu sahnenin dayandığı iddialar (research/claims.json). */
  claimIds: z.array(z.string()).optional(),
  /**
   * Ses efekti (`master` adımında eklenir). Verilmezse: rakam kartı → hit, harita → whoosh, diğerleri → yok.
   * wind/rumble sahne boyunca sürer; hit/whoosh sahne başında çalar. "none" otomatik efekti kapatır.
   */
  sfx: z.enum(['none', 'hit', 'whoosh', 'wind', 'rumble']).optional(),
  /** Görselin üstünde hareketli katman: dust = yatay savrulan toz (fırtına/rüzgâr sahneleri). */
  overlay: z.enum(['none', 'dust']).optional(),
});

export const shortSegmentSchema = z.object({
  sceneId: z.string(),
  /** Sahnenin başından kırpılacak saniye. */
  trimStart: z.number().min(0).optional(),
  /** Sahnenin sonundan kırpılacak saniye. */
  trimEnd: z.number().min(0).optional(),
  /** Dikey kadrajda bu sahne için odak noktası (sahnedeki focus'u ezer). */
  focus: focusSchema.optional(),
});

export const shortSchema = z.object({
  id,
  title: z.string().min(1),
  /** İlk saniyelerde ekranda beliren kanca cümlesi. */
  hook: z.string().optional(),
  layout: z.enum(['center-crop', 'split', 'text-focus']),
  /** Varsayılan: bottom (Shorts arayüzünün üstünde güvenli alanda). */
  captionPosition: z.enum(['top', 'center', 'bottom']).optional(),
  segments: z.array(shortSegmentSchema).min(1),
});

export const voiceSchema = z.object({
  /**
   * fish-audio → ücretli, yüksek kalite (API anahtarı gerekir)
   * espeak     → ücretsiz, yerel (eSpeak NG), robotik ses — taslak ve deneme için
   * elevenlabs → ücretli abonelik (kredi), doğal anlatıcı sesleri
   * kokoro     → ücretsiz, yerel, açık kaynak (Apache 2.0) Kokoro-82M; parça parça üretim + doğal duraklama
   */
  provider: z.enum(['fish-audio', 'espeak', 'elevenlabs', 'kokoro']),
  /** Kokoro ses adı (ör. "bm_george", "am_michael"). Varsayılan "bm_george". */
  kokoroVoice: z.string().optional(),
  /** Kokoro için insanlaştırma hattı (humanizer/): prosodi planı + son işleme + QC. Varsayılan açık. */
  humanize: z
    .object({
      enabled: z.boolean().optional(),
      engine: z.enum(['auto', 'hangry', 'local']).optional(),
      breaths: z.boolean().optional(),
    })
    .optional(),
  /** ElevenLabs ses kimliği (voice_id). Boşsa ELEVENLABS_VOICE_ID kullanılır. */
  voiceId: z.string().optional(),
  /** Fish Audio ses modeli kimliği. Boşsa FISH_AUDIO_VOICE_ID kullanılır. */
  referenceId: z.string().optional(),
  /** eSpeak NG ses adı (ör. "tr", "tr+m3", "tr+f3"). Varsayılan "tr+m3". */
  espeakVoice: z.string().optional(),
  /** Konuşma hızı (1 = normal). */
  speed: z.number().min(0.5).max(2).optional(),
  /**
   * ElevenLabs v3/v4 stability: 0 = Creative (en duygulu, ara sıra tuhaf okuma), 0.5 = Natural (varsayılan),
   * 1 = Robust (en tutarlı, tekdüze). Boşsa sesin kendi ayarı kullanılır.
   */
  stability: z.number().min(0).max(1).optional(),
});

/** Arka plan müziği ve efekt ayarları (`master` adımı). Müzik kodla üretilir; harici dosya/lisans yok. */
export const soundSchema = z.object({
  /** documentary: koyu, alçak ambiyans · curious: hafif, meraklı ritim · none: müzik yok */
  music: z.enum(['documentary', 'curious', 'none']).default('documentary'),
  /** Müziğin konuşmaya göre seviyesi (dB, negatif). Varsayılan −18. */
  musicLevelDb: z.number().min(-40).max(-6).optional(),
  /** Otomatik ve sahne efektleri açık mı. */
  sfx: z.boolean().default(true),
  /**
   * Kodla üretilen müzik yerine bir müzik dosyası (proje klasörüne göre yol). Manifestte lisansıyla kayıtlı olmalı.
   * Verilirse `music` yok sayılır (none hariç).
   */
  musicFile: z.string().optional(),
  /** Müzik dosyasının kaçıncı saniyesinden başlansın */
  musicStartSeconds: z.number().min(0).optional(),
  /**
   * Anlatım sesine uygulanan işleme: natural = hafif EQ (200 Hz sıcaklık, 3 kHz kesim), "s" yumuşatma,
   * 3:1 sıkıştırma ve çok kısa oda yankısı. Yapay zekâ sesinin "kuru" tınısını azaltır. Varsayılan: none.
   */
  voiceFx: z.enum(['none', 'natural']).optional(),
  /** Bu sahneler boyunca müzik tamamen susar (bilinçli sessizlik anı) */
  muteMusicScenes: z.array(z.string()).optional(),
});

/** Görünüm: renk tonu ve sahne geçişi. */
export const lookSchema = z.object({
  /** Tüm görsellere ortak renk tonu (arşiv malzemesini tek renk dünyasında toplar) */
  grade: z.enum(['none', 'sepia', 'cool']).default('none'),
  /** dip: her sahne siyaha kararıp açılır (eski) · cut: düz kesme */
  transition: z.enum(['dip', 'cut']).default('dip'),
  /** off: videoya gömülü altyazı yok (.srt yine üretilir, YouTube'a ayrı yüklenir) */
  captions: z.enum(['on', 'off']).default('on'),
});

export const scenarioSchema = z.object({
  id,
  title: z.string().min(1),
  /** Kanal adı (başlık kartındaki üst yazı). Verilmezse BRAND (Hidden Systems). */
  brand: z.string().optional(),
  language: z.string().default('tr'),
  voice: voiceSchema.optional(),
  sound: soundSchema.optional(),
  look: lookSchema.optional(),
  scenes: z.array(sceneSchema).min(1),
  shorts: z.array(shortSchema).default([]),
});

export type Focus = z.infer<typeof focusSchema>;
export type Motion = z.infer<typeof motionSchema>;
export type Visual = z.infer<typeof visualSchema>;
export type Scene = z.infer<typeof sceneSchema>;
export type ShortSpec = z.infer<typeof shortSchema>;
export type ShortSegment = z.infer<typeof shortSegmentSchema>;
export type Scenario = z.infer<typeof scenarioSchema>;
export type Sound = z.infer<typeof soundSchema>;

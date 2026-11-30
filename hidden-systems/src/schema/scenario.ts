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

/** Görselin kullandığı dosya (lisans kaydı gereken), yoksa undefined. */
export const visualSrc = (v: z.infer<typeof visualSchema> | undefined): string | undefined => {
  if (!v) return undefined;
  if (v.kind === 'image' || v.kind === 'video') return v.src;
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
   */
  provider: z.enum(['fish-audio', 'espeak', 'elevenlabs']),
  /** ElevenLabs ses kimliği (voice_id). Boşsa ELEVENLABS_VOICE_ID kullanılır. */
  voiceId: z.string().optional(),
  /** Fish Audio ses modeli kimliği. Boşsa FISH_AUDIO_VOICE_ID kullanılır. */
  referenceId: z.string().optional(),
  /** eSpeak NG ses adı (ör. "tr", "tr+m3", "tr+f3"). Varsayılan "tr+m3". */
  espeakVoice: z.string().optional(),
  /** Konuşma hızı (1 = normal). */
  speed: z.number().min(0.5).max(2).optional(),
});

export const scenarioSchema = z.object({
  id,
  title: z.string().min(1),
  language: z.string().default('tr'),
  voice: voiceSchema.optional(),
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

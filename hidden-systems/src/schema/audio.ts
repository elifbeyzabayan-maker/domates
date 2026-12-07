import {z} from 'zod';

/**
 * audio/manifest.json — `voice` komutunun yazdığı ses önbelleği.
 * `hash` metin + ses ayarlarından hesaplanır; değişmediyse ses yeniden üretilmez.
 */
export const audioEntrySchema = z.object({
  file: z.string(),
  hash: z.string(),
  durationInSeconds: z.number().positive(),
  createdAt: z.string(),
  /** Kelime zamanları (sahne sesine göre saniye). ElevenLabs with-timestamps ile gelir; yoksa altyazı orantılı dağıtılır. */
  words: z.array(z.object({w: z.string(), s: z.number(), e: z.number()})).optional(),
});

export const audioManifestSchema = z.object({
  version: z.literal(1),
  scenes: z.record(z.string(), audioEntrySchema),
});

export type WordTiming = {w: string; s: number; e: number};
export type AudioEntry = z.infer<typeof audioEntrySchema>;
export type AudioManifest = z.infer<typeof audioManifestSchema>;

export const emptyAudioManifest = (): AudioManifest => ({version: 1, scenes: {}});

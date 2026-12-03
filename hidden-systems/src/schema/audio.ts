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
});

export const audioManifestSchema = z.object({
  version: z.literal(1),
  scenes: z.record(z.string(), audioEntrySchema),
});

export type AudioEntry = z.infer<typeof audioEntrySchema>;
export type AudioManifest = z.infer<typeof audioManifestSchema>;

export const emptyAudioManifest = (): AudioManifest => ({version: 1, scenes: {}});

import {z} from 'zod';

export const licenseSchema = z.enum([
  'CC0',
  'public-domain',
  'CC-BY-2.0',
  'CC-BY-2.5',
  'CC-BY-3.0',
  'CC-BY-4.0',
  'CC-BY-SA-2.0',
  'CC-BY-SA-2.5',
  'CC-BY-SA-3.0',
  'CC-BY-SA-4.0',
  'Pexels',
  'Unsplash',
  'Pixabay',
  'licensed-stock',
  'own',
  'AI-generated',
]);

/** Atıf zorunlu lisanslar (tüm CC BY / CC BY-SA sürümleri) */
export const ATTRIBUTION_REQUIRED = new Set(licenseSchema.options.filter((l) => l.startsWith('CC-BY')));
/** Kaynak URL'si gerekmeyen lisanslar */
export const NO_SOURCE_NEEDED = new Set(['own', 'AI-generated']);

export const assetSchema = z.object({
  /** Proje klasörüne göre yol, ör. "assets/images/cable.jpg" */
  file: z.string().min(1),
  sourceUrl: z.url().optional(),
  author: z.string().optional(),
  license: licenseSchema,
  /** Görselin gerçekte ne gösterdiği — sahnenin visualBrief'i ile karşılaştırılır. */
  depicts: z.string().min(1),
  /** Açıklamaya yazılacak atıf metni */
  attribution: z.string().optional(),
  /** AI-generated için kullanılan araç / prompt notu, licensed-stock için lisans no. vb. */
  notes: z.string().optional(),
});

export const assetManifestSchema = z.object({
  assets: z.array(assetSchema),
});

export type Asset = z.infer<typeof assetSchema>;
export type AssetManifest = z.infer<typeof assetManifestSchema>;

import {z} from 'zod';

/** YYYY, YYYY-MM veya YYYY-MM-DD */
const partialDate = z
  .string()
  .regex(/^\d{4}(-\d{2}(-\d{2})?)?$/, 'Tarih YYYY, YYYY-MM veya YYYY-MM-DD olmalı');

export const sourceTypeSchema = z.enum([
  'academic',
  'government',
  'news',
  'book',
  'report',
  'documentation',
  'interview',
  'other',
]);

export const sourceSchema = z.object({
  id: z.string().regex(/^src-[a-z0-9-]+$/, 'Kaynak kimliği "src-" ile başlamalı'),
  url: z.url(),
  title: z.string().min(1),
  publisher: z.string().min(1),
  /** Kaynağın yayın tarihi. Tarih yoksa (ör. canlı dokümantasyon) "undated" — uyarı verilir. */
  publishedAt: partialDate.or(z.literal('undated')),
  /** Kaynağa erişilen tarih */
  accessedAt: partialDate,
  type: sourceTypeSchema,
  notes: z.string().optional(),
});

export const sourcesFileSchema = z.object({
  sources: z.array(sourceSchema),
});

/**
 * supported  → en az bir kaynakla desteklenir, gerçek olarak anlatılabilir.
 * disputed   → kaynaklar çelişiyor; anlatımda temkinli dil gerekir (uyarı verilir).
 * unverified → henüz doğrulanmadı; senaryoda kullanılamaz.
 */
export const claimStatusSchema = z.enum(['supported', 'disputed', 'unverified']);

export const claimSchema = z.object({
  id: z.string().regex(/^c-[a-z0-9-]+$/, 'İddia kimliği "c-" ile başlamalı'),
  text: z.string().min(1),
  sourceIds: z.array(z.string()),
  status: claimStatusSchema,
  notes: z.string().optional(),
});

export const claimsFileSchema = z.object({
  claims: z.array(claimSchema),
});

export type Source = z.infer<typeof sourceSchema>;
export type Claim = z.infer<typeof claimSchema>;

import type {z} from 'zod';
import type {licenseSchema} from '../../../src/schema/assets';

export type License = z.infer<typeof licenseSchema>;

/** Bir görsel kaynağından dönen aday (henüz indirilmemiş). */
export type AssetCandidate = {
  source: 'pexels' | 'wikimedia-commons' | 'nasa' | 'loc' | 'archive';
  sourceId: string;
  kind: 'image' | 'video';
  /** Kaynaktaki sayfa (lisans/atıf için) */
  pageUrl: string;
  /** İndirilecek dosya */
  downloadUrl: string;
  /** Dosya uzantısı (nokta olmadan) */
  ext: string;
  width: number;
  height: number;
  durationSeconds?: number;
  author: string;
  authorUrl?: string;
  license: License;
  /** Lisans atıf istiyorsa hazır metin */
  attribution?: string;
  /** Kaynağın kendi açıklaması / alt metni — depicts için başlangıç noktası, doğrulanmalı */
  description: string;
  /** Telif dışı kısıtlamalar (ör. Commons: trademarked, personality rights) — elle kontrol edilmeli */
  restrictions?: string;
  /** Lisans/hak durumu indirme sırasında kaynağın kendi sayfasından doğrulanmalı (ör. Library of Congress) */
  verifyRightsAt?: string;
};

export type SearchOptions = {
  query: string;
  kind: 'image' | 'video';
  limit: number;
};

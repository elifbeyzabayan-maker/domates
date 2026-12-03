import {env} from '../env';
import type {AssetCandidate, SearchOptions} from './types';

/**
 * Pexels API — https://www.pexels.com/api/
 * Anahtar: PEXELS_API_KEY (Authorization başlığı, önek yok).
 * Lisans: Pexels License — ücretsiz, ticari kullanım serbest, atıf zorunlu değil.
 * Dikkat: tanınabilir kişi/marka içeren görüntülerde ek haklar gerekebilir.
 */
const BASE = 'https://api.pexels.com';

type PexelsPhoto = {
  id: number;
  width: number;
  height: number;
  url: string;
  photographer: string;
  photographer_url: string;
  alt: string;
  src: {original: string; large2x: string};
};
type PexelsVideoFile = {quality: string | null; file_type: string; width: number | null; height: number | null; link: string};
type PexelsVideo = {
  id: number;
  width: number;
  height: number;
  url: string;
  duration: number;
  user: {name: string; url: string};
  video_files: PexelsVideoFile[];
};

/** Pexels sayfa URL'sindeki slug'dan okunabilir açıklama (videolarda alt metin yok). */
export const describeFromUrl = (url: string) => {
  const slug = url.replace(/\/$/, '').split('/').pop() ?? '';
  return slug.replace(/-\d+$/, '').replace(/-/g, ' ').trim();
};

/** 1920 genişliğe en yakın (altında kalmayan) mp4 dosyası; yoksa en büyüğü. */
export const pickVideoFile = (files: PexelsVideoFile[]) => {
  const mp4 = files.filter((f) => f.file_type === 'video/mp4' && f.width && f.height);
  const atLeastHd = mp4.filter((f) => (f.width ?? 0) >= 1920).sort((a, b) => (a.width ?? 0) - (b.width ?? 0));
  return atLeastHd[0] ?? mp4.sort((a, b) => (b.width ?? 0) - (a.width ?? 0))[0];
};

export const mapPhoto = (p: PexelsPhoto): AssetCandidate => ({
  source: 'pexels',
  sourceId: String(p.id),
  kind: 'image',
  pageUrl: p.url,
  downloadUrl: p.width > 3840 ? p.src.large2x : p.src.original,
  ext: 'jpg',
  width: p.width,
  height: p.height,
  author: p.photographer,
  authorUrl: p.photographer_url,
  license: 'Pexels',
  attribution: `Photo by ${p.photographer} on Pexels`,
  description: p.alt || describeFromUrl(p.url),
});

export const mapVideo = (v: PexelsVideo): AssetCandidate | null => {
  const f = pickVideoFile(v.video_files);
  if (!f) return null;
  return {
    source: 'pexels',
    sourceId: String(v.id),
    kind: 'video',
    pageUrl: v.url,
    downloadUrl: f.link,
    ext: 'mp4',
    width: f.width ?? v.width,
    height: f.height ?? v.height,
    durationSeconds: v.duration,
    author: v.user.name,
    authorUrl: v.user.url,
    license: 'Pexels',
    attribution: `Video by ${v.user.name} on Pexels`,
    description: describeFromUrl(v.url),
  };
};

export const searchPexels = async ({query, kind, limit}: SearchOptions): Promise<AssetCandidate[]> => {
  const key = env('PEXELS_API_KEY');
  if (!key) throw new Error('PEXELS_API_KEY tanımlı değil (.env) — https://www.pexels.com/api/ adresinden ücretsiz alınır');
  const params = new URLSearchParams({query, per_page: String(Math.min(limit, 40)), orientation: 'landscape'});
  const path = kind === 'video' ? `/videos/search?${params}&size=large` : `/v1/search?${params}`;
  const res = await fetch(BASE + path, {headers: {Authorization: key}});
  if (!res.ok) throw new Error(`Pexels HTTP ${res.status}: ${(await res.text()).slice(0, 300)}`);
  const data = (await res.json()) as {photos?: PexelsPhoto[]; videos?: PexelsVideo[]};
  return kind === 'video'
    ? (data.videos ?? []).map(mapVideo).filter((c): c is AssetCandidate => c !== null)
    : (data.photos ?? []).map(mapPhoto);
};

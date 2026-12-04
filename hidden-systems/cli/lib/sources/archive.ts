import type {AssetCandidate, SearchOptions} from './types';

/**
 * Internet Archive — https://archive.org (anahtar gerekmez).
 * Yalnızca lisans alanı açıkça kamu malı (Public Domain Mark) ya da CC0 olan öğeler kabul edilir;
 * Prelinger Archives gibi koleksiyonlar çoğunlukla bu şekilde işaretlidir.
 * Not: dosyalar archive.org/download/... üzerinden farklı sunuculara (dnXXXX.ca.archive.org,
 * iaXXXX.us.archive.org) yönlenir; ortamın ağ ayarında *.archive.org izinli olmalı.
 */
const SEARCH = 'https://archive.org/advancedsearch.php';
const META = 'https://archive.org/metadata';

/** Videoda yalnızca belgesel/arşiv film koleksiyonları: genel aramada alakasız ve uygunsuz yüklemeler çıkıyor. */
const FILM_COLLECTIONS = ['prelinger', 'ephemera', 'fedflix', 'newsandpublicaffairs', 'universal_newsreels', 'britishpathe', 'library_of_congress', 'nasa', 'usnationalarchives'];

const PD_LICENSE = /creativecommons\.org\/(publicdomain\/(mark|zero)\/|licenses\/publicdomain\/?)/i;

type SearchDoc = {identifier: string; title?: string; licenseurl?: string; year?: string; creator?: string | string[]};
type FileEntry = {name: string; format?: string; size?: string; width?: string; height?: string; length?: string; source?: string};
type Metadata = {metadata: {title?: string; description?: string | string[]; licenseurl?: string; date?: string; creator?: string | string[]}; files: FileEntry[]};

const asText = (v: string | string[] | undefined) => (Array.isArray(v) ? v.join(' ') : (v ?? ''));
const clean = (s: string) => s.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();

/** Videolar için en iyi mp4: önce h.264 orijinal/türev, en büyük çözünürlük; 400 MB üstü atlanır. */
export const pickArchiveVideo = (files: FileEntry[]) =>
  files
    .filter((f) => /\.mp4$/i.test(f.name) && Number(f.size ?? 0) < 400e6)
    .sort((a, b) => Number(b.height ?? 0) - Number(a.height ?? 0) || Number(b.size ?? 0) - Number(a.size ?? 0))[0];

export const pickArchiveImage = (files: FileEntry[]) =>
  files
    .filter((f) => /\.(jpe?g|png)$/i.test(f.name) && f.source === 'original' && !/thumb|__ia_/i.test(f.name))
    .sort((a, b) => Number(b.size ?? 0) - Number(a.size ?? 0))[0];

const fetchJson = async <T>(url: string): Promise<T> => {
  for (let i = 0; i < 3; i++) {
    const res = await fetch(url);
    if (res.ok) return (await res.json()) as T;
    if (res.status < 500) throw new Error(`archive.org HTTP ${res.status}: ${url}`);
    await new Promise((r) => setTimeout(r, 2000 * (i + 1)));
  }
  throw new Error(`archive.org yanıt vermedi: ${url}`);
};

export const searchArchive = async ({query, kind, limit}: SearchOptions): Promise<AssetCandidate[]> => {
  const mediatype = kind === 'video' ? 'movies' : 'image';
  const scope = kind === 'video' ? ` AND (${FILM_COLLECTIONS.map((c) => `collection:${c}`).join(' OR ')})` : '';
  const q = `(${query}) AND mediatype:${mediatype} AND licenseurl:*publicdomain*${scope}`;
  const params = new URLSearchParams({q, rows: String(Math.min(limit * 3, 60)), output: 'json'});
  for (const f of ['identifier', 'title', 'licenseurl', 'year', 'creator']) params.append('fl[]', f);
  const data = await fetchJson<{response: {docs: SearchDoc[]}}>(`${SEARCH}?${params}`);
  const out: AssetCandidate[] = [];
  for (const doc of data.response.docs) {
    if (out.length >= limit) break;
    if (!doc.licenseurl || !PD_LICENSE.test(doc.licenseurl)) continue;
    const meta = await fetchJson<Metadata>(`${META}/${encodeURIComponent(doc.identifier)}`);
    // Lisansı öğenin kendi kaydından tekrar doğrula
    if (!meta.metadata?.licenseurl || !PD_LICENSE.test(meta.metadata.licenseurl)) continue;
    const file = kind === 'video' ? pickArchiveVideo(meta.files) : pickArchiveImage(meta.files);
    if (!file) continue;
    const ext = file.name.split('.').pop()!.toLowerCase();
    const author = clean(asText(meta.metadata.creator)) || 'Internet Archive';
    const title = clean(meta.metadata.title ?? doc.identifier);
    const desc = clean(asText(meta.metadata.description)).slice(0, 400);
    out.push({
      source: 'archive',
      sourceId: doc.identifier,
      kind,
      pageUrl: `https://archive.org/details/${doc.identifier}`,
      downloadUrl: `https://archive.org/download/${doc.identifier}/${encodeURIComponent(file.name)}`,
      ext: ext === 'jpeg' ? 'jpg' : ext,
      width: Number(file.width ?? 0) || 640,
      height: Number(file.height ?? 0) || 480,
      durationSeconds: file.length ? Math.round(Number(file.length)) : undefined,
      author,
      license: 'public-domain',
      attribution: `${title} — ${author} (Internet Archive, public domain)`,
      description: `${title}${meta.metadata.date ? ` (${meta.metadata.date})` : ''} — ${desc}`,
      restrictions:
        'Kamu malı işaretli; yine de içerikte telifli müzik/marka/tanınabilir özel kişi olup olmadığını izleyerek kontrol edin',
    });
  }
  return out;
};

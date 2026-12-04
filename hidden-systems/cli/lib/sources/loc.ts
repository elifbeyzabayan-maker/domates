import type {AssetCandidate, SearchOptions} from './types';

/**
 * Library of Congress — https://www.loc.gov/apis/ (anahtar gerekmez; yanıtlar yavaş olabilir).
 * Arama sonuçları hak bilgisini içermez: her öğenin hak durumu `add` sırasında öğe sayfasından
 * okunur ve yalnızca "No known restrictions on publication" ise kabul edilir (bkz. verifyLocRights).
 * Görseller IIIF ile 3840 px'e sığacak şekilde indirilir.
 */
const SEARCH = 'https://www.loc.gov/photos/';
const UA = 'Mozilla/5.0 (compatible; HiddenSystemsAssetFetcher/0.1)';
const TARGET = 3840;

type LocResult = {
  id: string;
  url: string;
  title: string;
  date?: string;
  image_url?: string[];
  contributor?: string[];
  access_restricted?: boolean;
  description?: string[];
};

/** IIIF bağlantısındaki #h=..&w=.. ve pct:NN değerinden tam çözünürlüğü hesaplar. */
export const iiifFullSize = (url: string) => {
  const pct = Number(url.match(/\/full\/pct:([\d.]+)\//)?.[1] ?? 100);
  const w = Number(url.match(/[#&]w=(\d+)/)?.[1] ?? 0);
  const h = Number(url.match(/[#&]h=(\d+)/)?.[1] ?? 0);
  return {width: Math.round((w * 100) / pct), height: Math.round((h * 100) / pct)};
};

/** En fazla 3840x3840 kutuya sığan IIIF indirme adresi. */
export const iiifDownloadUrl = (url: string) =>
  url.split('#')[0].replace(/\/full\/pct:[\d.]+\//, `/full/!${TARGET},${TARGET}/`);

/** IIIF yoksa: arama sonucundaki en büyük düz jpg (çoğunlukla ≤1024 px). */
export const largestStorageJpg = (urls: string[]) =>
  urls
    .filter((u) => u.includes('/storage-services/') && /\.jpe?g#/i.test(u))
    .map((u) => ({url: u.split('#')[0], width: Number(u.match(/[#&]w=(\d+)/)?.[1] ?? 0), height: Number(u.match(/[#&]h=(\d+)/)?.[1] ?? 0)}))
    .sort((a, b) => b.width - a.width)[0];

export const mapLocResult = (r: LocResult): AssetCandidate | null => {
  if (r.access_restricted) return null;
  const urls = r.image_url ?? [];
  const iiif = urls.filter((u) => u.includes('/iiif/')).pop();
  let downloadUrl: string;
  let width: number;
  let height: number;
  if (iiif) {
    const full = iiifFullSize(iiif);
    const scale = Math.min(1, TARGET / Math.max(full.width || 1, full.height || 1));
    downloadUrl = iiifDownloadUrl(iiif);
    width = Math.round(full.width * scale);
    height = Math.round(full.height * scale);
  } else {
    const jpg = largestStorageJpg(urls);
    if (!jpg) return null;
    ({url: downloadUrl, width, height} = jpg);
  }
  const id = r.url.replace(/\/$/, '').split('/').pop() ?? r.id;
  const author = r.contributor?.[0] ?? 'Library of Congress';
  return {
    source: 'loc',
    sourceId: id,
    kind: 'image',
    pageUrl: r.url,
    downloadUrl,
    ext: 'jpg',
    width,
    height,
    author,
    // Ön değer; add sırasında verifyLocRights ile doğrulanır, doğrulanamazsa eklenmez
    license: 'public-domain',
    attribution: `${author} / Library of Congress`,
    description: `${r.title}${r.date ? ` (${r.date})` : ''}`,
    verifyRightsAt: `${r.url.replace(/\/?$/, '/')}?fo=json`,
  };
};

/**
 * Hak metni açıkça kısıtlamasız mı? LoC iki ifade kullanır:
 * "No known restrictions on publication" ve (FSA/OWI negatifleri için)
 * "... are in the public domain and are free to use and reuse".
 * World Digital Library: "unaware of any copyright or other restrictions ... free to use and reuse".
 */
export const isLocRightsOk = (text: string) =>
  /no known restrictions/i.test(text) ||
  /\bin the public domain and (are )?free to use and reuse\b/i.test(text) ||
  /unaware of any copyright or other restrictions[\s\S]*free to use and reuse/i.test(text);

/** Öğe sayfasından hak durumunu okur; yalnızca açıkça kısıtlamasızsa true. 5xx'te 3 kez dener. */
export const verifyLocRights = async (itemJsonUrl: string): Promise<{ok: boolean; text: string}> => {
  let res: Response | undefined;
  for (let attempt = 0; attempt < 3; attempt++) {
    res = await fetch(itemJsonUrl, {headers: {'User-Agent': UA}, signal: AbortSignal.timeout(120_000)});
    if (res.status < 500) break;
    await new Promise((r) => setTimeout(r, 3000 * (attempt + 1)));
  }
  if (!res || !res.ok) return {ok: false, text: `HTTP ${res?.status ?? '?'}`};
  const data = (await res.json()) as {item?: {rights_advisory?: string[] | string; rights?: string[] | string}};
  const raw = data.item?.rights_advisory ?? data.item?.rights ?? '';
  const text = (Array.isArray(raw) ? raw.join(' ') : raw).trim();
  return {ok: isLocRightsOk(text), text: text || 'hak bilgisi yok'};
};

export const searchLoc = async ({query, kind, limit}: SearchOptions): Promise<AssetCandidate[]> => {
  if (kind === 'video') throw new Error('Library of Congress entegrasyonu şimdilik yalnızca görsel (image) destekler');
  const params = new URLSearchParams({q: query, fo: 'json', c: String(Math.min(limit * 2, 50))});
  const res = await fetch(`${SEARCH}?${params}`, {headers: {'User-Agent': UA}, signal: AbortSignal.timeout(120_000)});
  if (!res.ok) throw new Error(`Library of Congress HTTP ${res.status}`);
  const data = (await res.json()) as {results?: LocResult[]};
  return (data.results ?? [])
    .map(mapLocResult)
    .filter((c): c is AssetCandidate => c !== null)
    // Yüksek çözünürlüklüler önce
    .sort((a, b) => b.width - a.width)
    .slice(0, limit);
};

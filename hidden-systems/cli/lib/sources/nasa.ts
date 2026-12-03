import type {AssetCandidate, SearchOptions} from './types';

/**
 * NASA Image and Video Library — https://images.nasa.gov (anahtar gerekmez).
 * NASA materyali genel olarak telif korumasında değildir (kamu malı), ANCAK:
 * - NASA logoları/amblemleri ve NASA'nın onayını ima eden kullanım yasaktır;
 * - bazı görsellerde üçüncü taraf hakları olabilir (açıklama/fotoğrafçı alanını kontrol edin).
 * https://www.nasa.gov/nasa-brand-center/images-and-media/
 */
const API = 'https://images-api.nasa.gov/search';
const MAX_WIDTH = 6000;

type NasaLink = {href: string; rel: string; render?: string; width?: number; height?: number};
type NasaData = {
  nasa_id: string;
  title: string;
  description?: string;
  center?: string;
  date_created?: string;
  photographer?: string;
  secondary_creator?: string;
  media_type: string;
};
type NasaItem = {href: string; data: NasaData[]; links?: NasaLink[]};

export const NASA_RESTRICTIONS =
  'NASA logosu/amblemi kullanılamaz ve NASA onayı ima edilemez; açıklamada üçüncü taraf hakkı (©) varsa kullanmayın';

/** En büyük, makul boyutlu jpg: önce orijinal (canonical), çok büyükse en büyük alternatif. */
export const pickNasaImage = (links: NasaLink[]) => {
  const imgs = links.filter((l) => l.render === 'image' && /\.jpe?g$/i.test(l.href) && l.width && l.height);
  const canonical = imgs.find((l) => l.rel === 'canonical');
  if (canonical && (canonical.width ?? 0) <= MAX_WIDTH) return canonical;
  return imgs.filter((l) => (l.width ?? 0) <= MAX_WIDTH).sort((a, b) => (b.width ?? 0) - (a.width ?? 0))[0];
};

export const mapNasaItem = (item: NasaItem): AssetCandidate | null => {
  const d = item.data[0];
  if (!d || d.media_type !== 'image' || !item.links) return null;
  const img = pickNasaImage(item.links);
  if (!img) return null;
  const desc = (d.description ?? d.title).replace(/\s+/g, ' ').trim();
  // Açıklamada açık telif bildirimi varsa adayı ele
  if (/©|copyright/i.test(desc)) return null;
  const author = d.photographer ?? d.secondary_creator ?? `NASA${d.center ? ` (${d.center})` : ''}`;
  return {
    source: 'nasa',
    sourceId: d.nasa_id,
    kind: 'image',
    pageUrl: `https://images.nasa.gov/details/${encodeURIComponent(d.nasa_id)}`,
    downloadUrl: img.href,
    ext: 'jpg',
    width: img.width!,
    height: img.height!,
    author,
    license: 'public-domain',
    attribution: `Image: ${author} / NASA`,
    description: `${d.title}${d.date_created ? ` (${d.date_created.slice(0, 10)})` : ''} — ${desc}`,
    restrictions: NASA_RESTRICTIONS,
  };
};

export const searchNasa = async ({query, kind, limit}: SearchOptions): Promise<AssetCandidate[]> => {
  if (kind === 'video') throw new Error('NASA entegrasyonu şimdilik yalnızca görsel (image) destekler');
  const params = new URLSearchParams({q: query, media_type: 'image', page_size: String(Math.min(limit * 2, 100))});
  const res = await fetch(`${API}?${params}`);
  if (!res.ok) throw new Error(`NASA HTTP ${res.status}: ${(await res.text()).slice(0, 300)}`);
  const data = (await res.json()) as {collection: {items: NasaItem[]}};
  return data.collection.items
    .map(mapNasaItem)
    .filter((c): c is AssetCandidate => c !== null)
    .slice(0, limit);
};

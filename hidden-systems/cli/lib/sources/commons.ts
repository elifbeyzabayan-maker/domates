import {env} from '../env';
import type {AssetCandidate, License, SearchOptions} from './types';

/**
 * Wikimedia Commons — MediaWiki API (anahtar gerekmez).
 * Yalnızca ticari kullanıma uygun lisanslar kabul edilir: kamu malı, CC0, CC BY, CC BY-SA.
 * NC (ticari olmayan), ND (türev yasak), GFDL-only ve bilinmeyen lisanslar elenir.
 */
const API = 'https://commons.wikimedia.org/w/api.php';
/**
 * Wikimedia, istemcinin kendini ve bir iletişim adresini (URL veya e-posta) tanıtmasını şart koşar;
 * iletişim bilgisi olmayan isteklere 429 döner. Adres .env içindeki WIKIMEDIA_CONTACT'tan okunur.
 * https://meta.wikimedia.org/wiki/User-Agent_policy
 */
export const userAgent = () => {
  const contact = env('WIKIMEDIA_CONTACT');
  if (!contact) {
    throw new Error(
      'WIKIMEDIA_CONTACT tanımlı değil (.env). Wikimedia isteklerde bir iletişim adresi (URL veya e-posta) ister.',
    );
  }
  return `HiddenSystemsAssetFetcher/0.1 (${contact}) Node.js`;
};
/**
 * Küçük resim genişliği. 2560 px küçük resim istekleri bu ortamda 429 ile reddedildi; Wikimedia'nın
 * standart genişlikleri tercih ettiği varsayımıyla 4K adımı (3840) kullanılır. Henüz doğrulanmadı.
 */
const THUMB_WIDTH = 3840;

type Meta = Record<string, {value: string} | undefined>;
type ImageInfo = {
  url: string;
  thumburl?: string;
  thumbwidth?: number;
  thumbheight?: number;
  width: number;
  height: number;
  mime: string;
  descriptionurl: string;
  extmetadata?: Meta;
};
type Page = {pageid: number; title: string; imageinfo?: ImageInfo[]};

export const stripHtml = (html: string) =>
  html
    .replace(/<[^>]*>/g, ' ')
    .replace(/&amp;/g, '&')
    .replace(/&quot;/g, '"')
    .replace(/&#0?39;|&apos;/g, "'")
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/&nbsp;/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();

const CC_VERSIONS = new Set(['2.0', '2.5', '3.0', '4.0']);

/** Commons lisans meta verisini şemamızdaki lisansa çevirir; uygun değilse null. */
export const mapLicense = (code: string | undefined, shortName: string | undefined): License | null => {
  const c = (code ?? '').toLowerCase().trim();
  const s = (shortName ?? '').toLowerCase();
  if (/(^|-)nc(-|$)|(^|-)nd(-|$)/.test(c) || /\bnc\b|\bnd\b|non-?commercial|no ?deriv/.test(s)) return null;
  if (c === 'cc0' || s.startsWith('cc0')) return 'CC0';
  if (c === 'pd' || c.startsWith('pd-') || s.includes('public domain')) return 'public-domain';
  const by = c.match(/^cc-by-(\d\.\d)$/) ?? s.match(/^cc by (\d\.\d)$/);
  if (by && CC_VERSIONS.has(by[1])) return `CC-BY-${by[1]}` as License;
  const bysa = c.match(/^cc-by-sa-(\d\.\d)$/) ?? s.match(/^cc by-sa (\d\.\d)$/);
  if (bysa && CC_VERSIONS.has(bysa[1])) return `CC-BY-SA-${bysa[1]}` as License;
  return null;
};

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

/**
 * Wikimedia'ya istek: 429/503'te Retry-After'a (yoksa 2, 4, 8 sn) uyarak en fazla 4 deneme.
 * Ortak IP'li bulut ortamlarında anonim istekler zaman zaman sınırlanır.
 */
export const wikimediaFetch = async (url: string, log: (m: string) => void = () => {}) => {
  for (let attempt = 1; ; attempt++) {
    const res = await fetch(url, {headers: {'User-Agent': userAgent()}});
    if ((res.status !== 429 && res.status !== 503) || attempt === 4) return res;
    const retryAfter = Number(res.headers.get('retry-after'));
    const waitMs = Math.min(30_000, (Number.isFinite(retryAfter) && retryAfter > 0 ? retryAfter : 2 ** attempt) * 1000);
    log(`Wikimedia ${res.status} — ${Math.round(waitMs / 1000)} sn sonra yeniden denenecek (${attempt}/3)`);
    await res.body?.cancel();
    await sleep(waitMs);
  }
};

const extFromUrl = (url: string) => (url.split('?')[0].split('.').pop() ?? 'jpg').toLowerCase();

export const mapPage = (p: Page): AssetCandidate | null => {
  const ii = p.imageinfo?.[0];
  if (!ii || !ii.mime.startsWith('image/')) return null;
  const m = ii.extmetadata ?? {};
  const license = mapLicense(m.License?.value, m.LicenseShortName?.value);
  if (!license) return null;
  // SVG (haritalar) ve çok büyük/TIFF dosyalar için Commons'un ürettiği raster küçük resim kullanılır
  const useThumb = Boolean(ii.thumburl) && (ii.mime === 'image/svg+xml' || ii.mime === 'image/tiff' || ii.width > THUMB_WIDTH);
  const downloadUrl = useThumb ? ii.thumburl! : ii.url;
  const author = stripHtml(m.Artist?.value ?? '') || 'Bilinmiyor';
  const shortName = m.LicenseShortName?.value ?? license;
  const title = p.title.replace(/^File:/, '').replace(/\.[a-z0-9]+$/i, '');
  const restrictions = stripHtml(m.Restrictions?.value ?? '');
  return {
    source: 'wikimedia-commons',
    sourceId: String(p.pageid),
    kind: 'image',
    pageUrl: ii.descriptionurl,
    downloadUrl,
    ext: extFromUrl(downloadUrl),
    width: useThumb ? (ii.thumbwidth ?? ii.width) : ii.width,
    height: useThumb ? (ii.thumbheight ?? ii.height) : ii.height,
    author,
    license,
    attribution: license === 'public-domain' || license === 'CC0' ? undefined : `${author} / Wikimedia Commons / ${shortName}`,
    description: stripHtml(m.ImageDescription?.value ?? '') || stripHtml(m.ObjectName?.value ?? '') || title,
    restrictions: restrictions || undefined,
  };
};

export const searchCommons = async ({query, kind, limit}: SearchOptions): Promise<AssetCandidate[]> => {
  if (kind === 'video') throw new Error('Wikimedia Commons entegrasyonu şimdilik yalnızca görsel (image) destekler');
  const params = new URLSearchParams({
    action: 'query',
    format: 'json',
    generator: 'search',
    gsrsearch: `${query} filetype:bitmap|drawing`,
    gsrnamespace: '6',
    // Lisansı uygun olmayanlar elendiği için fazladan çek
    gsrlimit: String(Math.min(limit * 3, 50)),
    prop: 'imageinfo',
    iiprop: 'url|size|mime|extmetadata',
    iiurlwidth: String(THUMB_WIDTH),
  });
  const res = await wikimediaFetch(`${API}?${params}`, (m) => console.log(m));
  if (!res.ok) throw new Error(`Wikimedia Commons HTTP ${res.status}: ${(await res.text()).slice(0, 300)}`);
  const data = (await res.json()) as {query?: {pages?: Record<string, Page & {index?: number}>}};
  const pages = Object.values(data.query?.pages ?? {}).sort((a, b) => (a.index ?? 0) - (b.index ?? 0));
  return pages
    .map(mapPage)
    .filter((c): c is AssetCandidate => c !== null)
    .slice(0, limit);
};

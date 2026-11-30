import {existsSync, mkdirSync, statSync, writeFileSync} from 'node:fs';
import {dirname} from 'node:path';
import {userAgent} from './commons';

const MAX_BYTES = 400 * 1024 * 1024;

/** Dosyayı indirir; zaten varsa tekrar indirmez. Boyut sınırı: 400 MB. */
export const download = async (url: string, dest: string): Promise<{bytes: number; skipped: boolean}> => {
  if (existsSync(dest)) return {bytes: statSync(dest).size, skipped: true};
  // Wikimedia dosyaları için kimlik zorunlu; diğer kaynaklar için zararsız
  const headers: Record<string, string> = url.includes('wikimedia.org') ? {'User-Agent': userAgent()} : {};
  const res = await fetch(url, {headers});
  if (!res.ok) throw new Error(`İndirme başarısız (HTTP ${res.status}): ${url}`);
  const len = Number(res.headers.get('content-length') ?? 0);
  if (len > MAX_BYTES) throw new Error(`Dosya çok büyük (${Math.round(len / 1e6)} MB): ${url}`);
  const buf = Buffer.from(await res.arrayBuffer());
  if (buf.length > MAX_BYTES) throw new Error(`Dosya çok büyük (${Math.round(buf.length / 1e6)} MB)`);
  mkdirSync(dirname(dest), {recursive: true});
  writeFileSync(dest, buf);
  return {bytes: buf.length, skipped: false};
};

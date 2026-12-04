import {execFileSync} from 'node:child_process';
import {existsSync, mkdtempSync, rmSync, statSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import type {Asset} from '../../src/schema/assets';
import {log} from '../lib/log';
import {PROJECTS_DIR, readJson, writeJson} from '../lib/paths';

/** Uzun kenarı en fazla bu kadar piksel olan JPG üretilir (1080p'de yakınlaştırma payı için yeterli). */
const MAX_SIDE = 3000;

type LocFile = {mimetype?: string; url?: string; size?: number; width?: number; height?: number};

/** LoC öğesinin asıl taraması: en küçük boyutlu TIFF (çoğunlukla 8 bit "u.tif"), yoksa en büyük JPG. */
export const pickLocMaster = (files: LocFile[]) => {
  const tifs = files.filter((f) => f.mimetype === 'image/tiff' && f.url && (f.size ?? 0) > 0);
  if (tifs.length) return tifs.sort((a, b) => (a.size ?? 0) - (b.size ?? 0))[0];
  return files
    .filter((f) => f.mimetype === 'image/jpeg' && f.url)
    .sort((a, b) => (b.width ?? 0) - (a.width ?? 0))[0];
};

const dims = (file: string) => {
  const out = execFileSync('ffprobe', ['-v', 'error', '-select_streams', 'v', '-show_entries', 'stream=width,height', '-of', 'csv=p=0', file]).toString();
  const [w, h] = out.trim().split(',').map(Number);
  return {w, h};
};

/**
 * assets upgrade <slug>: Library of Congress görsellerini asıl taramalarıyla (TIFF) değiştirir.
 * Arama sonuçları çoğunlukla ≤1024 px kopya döndürür; 1920 px ekranda bulanık görünür.
 * Kırpılmış türevler (-crop) değiştirilmez; onları yeniden kırpmak gerekir.
 */
export const assetsUpgrade = async (slug: string) => {
  const manifestFile = join(PROJECTS_DIR, slug, 'assets', 'manifest.json');
  const manifest = readJson(manifestFile) as {assets: Asset[]};
  const tmp = mkdtempSync(join(tmpdir(), 'hs-upgrade-'));
  let upgraded = 0;
  try {
    for (const a of manifest.assets) {
      const id = a.sourceUrl?.match(/loc\.gov\/item\/([^/]+)/)?.[1];
      // Daha önce yükseltilmiş (ve belki elle kırpılmış) görsellere tekrar dokunma
      if (!id || /-(crop|wide|thumb)\./.test(a.file) || a.notes?.includes('yüksek çözünürlük')) continue;
      const file = join(PROJECTS_DIR, slug, a.file);
      if (!existsSync(file)) continue;
      const before = dims(file);
      if (Math.max(before.w, before.h) >= MAX_SIDE * 0.9) continue;
      let data: {resources?: {files?: LocFile[][]}[]} | undefined;
      for (let i = 0; i < 3 && !data; i++) {
        try {
          const res = await fetch(`https://www.loc.gov/item/${id}/?fo=json`);
          if (res.ok) data = (await res.json()) as typeof data;
          else log.warn(`${a.file}: LoC HTTP ${res.status}`);
        } catch (e) {
          log.warn(`${a.file}: LoC bağlantı hatası (${(e as Error).message}), tekrar deneniyor`);
        }
        if (!data) await new Promise((r) => setTimeout(r, 5000 * (i + 1)));
      }
      if (!data) {
        log.warn(`${a.file}: LoC kaydı alınamadı, atlandı`);
        continue;
      }
      const files = (data.resources ?? []).flatMap((r) => (r.files ?? []).flat());
      const master = pickLocMaster(files);
      if (!master?.url || master.url.includes('_150px')) continue;
      const raw = join(tmp, `raw-${id}`);
      try {
        execFileSync('curl', ['-sS', '-f', '--http1.1', '--retry', '4', '--retry-all-errors', '-m', '900', '-o', raw, master.url]);
      } catch {
        log.warn(`${a.file}: asıl tarama indirilemedi, atlandı`);
        continue;
      }
      const out = join(tmp, `${id}.jpg`);
      execFileSync('ffmpeg', [
        '-v', 'error', '-y', '-i', raw,
        '-vf', `scale='if(gt(iw,ih),min(${MAX_SIDE},iw),-2)':'if(gt(iw,ih),-2,min(${MAX_SIDE},ih))',format=yuvj444p`,
        '-q:v', '2', out,
      ]);
      const after = dims(out);
      if (after.w <= before.w) {
        log.info(`${a.file}: asıl tarama daha büyük değil (${after.w}px), atlandı`);
        continue;
      }
      execFileSync('cp', [out, file]);
      rmSync(raw, {force: true});
      a.notes = `${a.notes ?? ''}; yüksek çözünürlük: ${master.url} → ${after.w}x${after.h}`;
      upgraded++;
      writeJson(manifestFile, manifest);
      log.ok(`${a.file}: ${before.w}x${before.h} → ${after.w}x${after.h} (${Math.round(statSync(file).size / 1e5) / 10} MB)`);
    }
  } finally {
    rmSync(tmp, {recursive: true, force: true});
  }
  writeJson(manifestFile, manifest);
  log.ok(`${upgraded} görsel yükseltildi`);
};

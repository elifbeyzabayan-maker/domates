import {existsSync, readFileSync} from 'node:fs';
import {join} from 'node:path';
import {bundle} from '@remotion/bundler';
import {renderMedia, selectComposition} from '@remotion/renderer';
import {env} from './env';
import {hashDir, hashFile, sha256} from './hash';
import {log} from './log';
import {ENTRY_POINT, ROOT, readJson, writeJson} from './paths';

const browserExecutable = () => env('REMOTION_BROWSER_EXECUTABLE') ?? null;

let bundleCache: {publicDir: string; serveUrl: string} | null = null;

/** Remotion projesini paketler; publicDir = proje klasörü (görseller oradan okunur). */
export const getBundle = async (publicDir: string) => {
  if (bundleCache?.publicDir === publicDir) return bundleCache.serveUrl;
  log.info('Remotion paketleniyor…');
  const serveUrl = await bundle({entryPoint: ENTRY_POINT, publicDir});
  bundleCache = {publicDir, serveUrl};
  return serveUrl;
};

export type RenderJob = {
  compositionId: 'Main' | 'Short' | 'Test';
  inputProps: Record<string, unknown>;
  output: string;
  /** Proje klasörüne göre, çıktıyı etkileyen dosyalar (görsel + ses) */
  inputFiles: string[];
  publicDir: string;
};

const remotionVersion = () =>
  (JSON.parse(readFileSync(join(ROOT, 'node_modules', 'remotion', 'package.json'), 'utf8')) as {version: string}).version;

/** Aynı girdiler + aynı kod = aynı video. Değişmediyse render atlanır. */
export const renderKey = (job: RenderJob) =>
  sha256(
    JSON.stringify({
      v: 1,
      id: job.compositionId,
      props: job.inputProps,
      files: job.inputFiles.map((f) => [f, hashFile(join(job.publicDir, f))]),
      code: hashDir(join(ROOT, 'src')),
      remotion: remotionVersion(),
    }),
  );

type CacheFile = Record<string, string>;

export const readCache = (file: string): CacheFile => (existsSync(file) ? (readJson(file) as CacheFile) : {});

export const isUpToDate = (cacheFile: string, job: RenderJob, key: string) =>
  existsSync(job.output) && readCache(cacheFile)[job.output] === key;

export const markRendered = (cacheFile: string, job: RenderJob, key: string) => {
  const c = readCache(cacheFile);
  c[job.output] = key;
  writeJson(cacheFile, c);
};

export const render = async (job: RenderJob) => {
  const serveUrl = await getBundle(job.publicDir);
  const composition = await selectComposition({
    serveUrl,
    id: job.compositionId,
    inputProps: job.inputProps,
    browserExecutable: browserExecutable(),
  });
  let last = -1;
  await renderMedia({
    composition,
    serveUrl,
    codec: 'h264',
    crf: 18,
    audioBitrate: '192k',
    outputLocation: job.output,
    inputProps: job.inputProps,
    browserExecutable: browserExecutable(),
    // Sessiz taslaklarda da ses kanalı olsun (YouTube ve QC için)
    enforceAudioTrack: true,
    onProgress: ({progress}) => {
      const pct = Math.floor(progress * 10) * 10;
      if (pct !== last) {
        last = pct;
        process.stdout.write(`  %${pct}${pct === 100 ? '\n' : ''}`);
      }
    },
  });
  return composition;
};

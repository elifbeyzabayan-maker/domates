import {existsSync, mkdirSync, readFileSync, writeFileSync} from 'node:fs';
import {dirname, join, resolve} from 'node:path';
import {fileURLToPath} from 'node:url';

export const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..', '..');
export const PROJECTS_DIR = join(ROOT, 'projects');
export const OUT_DIR = join(ROOT, 'out');
export const ENTRY_POINT = join(ROOT, 'src', 'index.ts');

export const assertSlug = (slug: string | undefined): string => {
  if (!slug || !/^[a-z0-9][a-z0-9-]*$/.test(slug)) {
    throw new Error('Proje adı (slug) gerekli: küçük harf, rakam ve "-" (ör. denizalti-kablolari)');
  }
  return slug;
};

export const projectPaths = (slug: string) => {
  const dir = join(PROJECTS_DIR, slug);
  const out = join(OUT_DIR, slug);
  return {
    dir,
    scenario: join(dir, 'scenario.json'),
    notes: join(dir, 'research', 'notes.md'),
    sources: join(dir, 'research', 'sources.json'),
    claims: join(dir, 'research', 'claims.json'),
    assetManifest: join(dir, 'assets', 'manifest.json'),
    audioDir: join(dir, 'audio'),
    audioManifest: join(dir, 'audio', 'manifest.json'),
    out,
    mainVideo: join(out, 'main.mp4'),
    mainSrt: join(out, 'main.srt'),
    shortsDir: join(out, 'shorts'),
    credits: join(out, 'credits.txt'),
    renderCache: join(out, 'render-cache.json'),
  };
};

export type ProjectPaths = ReturnType<typeof projectPaths>;

export const readJson = (file: string): unknown => JSON.parse(readFileSync(file, 'utf8'));

export const writeJson = (file: string, data: unknown) => {
  mkdirSync(dirname(file), {recursive: true});
  writeFileSync(file, JSON.stringify(data, null, 2) + '\n');
};

export const writeText = (file: string, text: string) => {
  mkdirSync(dirname(file), {recursive: true});
  writeFileSync(file, text);
};

export const writeIfMissing = (file: string, content: string): boolean => {
  if (existsSync(file)) return false;
  writeText(file, content);
  return true;
};

import {existsSync} from 'node:fs';
import {join} from 'node:path';
import type {ZodType} from 'zod';
import {ATTRIBUTION_REQUIRED, NO_SOURCE_NEEDED, assetManifestSchema, type AssetManifest} from '../../src/schema/assets';
import {audioManifestSchema, emptyAudioManifest, type AudioManifest} from '../../src/schema/audio';
import {claimsFileSchema, sourcesFileSchema, type Claim, type Source} from '../../src/schema/research';
import {scenarioSchema, visualSrc, type Scenario} from '../../src/schema/scenario';
import {SHORT_MAX_SECONDS, buildShortTimeline, timelineDuration, FPS} from '../../src/lib/timing';
import {voiceHash, voiceSettings} from './voice-hash';
import {CliError, Issues} from './log';
import {projectPaths, readJson, type ProjectPaths} from './paths';

const parseFile = <T>(file: string, schema: ZodType<T>, label: string, issues: Issues): T | null => {
  if (!existsSync(file)) {
    issues.error(`${label} bulunamadı: ${file}`);
    return null;
  }
  let raw: unknown;
  try {
    raw = readJson(file);
  } catch (e) {
    issues.error(`${label} geçerli JSON değil: ${(e as Error).message}`);
    return null;
  }
  const r = schema.safeParse(raw);
  if (!r.success) {
    for (const i of r.error.issues) issues.error(`${label} › ${i.path.join('.') || '(kök)'}: ${i.message}`);
    return null;
  }
  return r.data;
};

export type Project = {
  slug: string;
  paths: ProjectPaths;
  scenario: Scenario | null;
  sources: Source[] | null;
  claims: Claim[] | null;
  assets: AssetManifest | null;
  audio: AudioManifest;
};

export const projectExists = (slug: string) => existsSync(projectPaths(slug).dir);

export const loadProject = (slug: string, issues: Issues, opts: {scenario?: boolean} = {}): Project => {
  const paths = projectPaths(slug);
  if (!existsSync(paths.dir)) throw new CliError(`Proje yok: ${paths.dir}. Önce: npm run hs -- research ${slug}`);
  const sources = parseFile(paths.sources, sourcesFileSchema, 'research/sources.json', issues)?.sources ?? null;
  const claims = parseFile(paths.claims, claimsFileSchema, 'research/claims.json', issues)?.claims ?? null;
  const assets = parseFile(paths.assetManifest, assetManifestSchema, 'assets/manifest.json', issues);
  const scenario =
    opts.scenario === false ? null : parseFile(paths.scenario, scenarioSchema, 'scenario.json', issues);
  const audio = existsSync(paths.audioManifest)
    ? (parseFile(paths.audioManifest, audioManifestSchema, 'audio/manifest.json', issues) ?? emptyAudioManifest())
    : emptyAudioManifest();
  return {slug, paths, scenario, sources, claims, assets, audio};
};

const dupes = (ids: string[]) => ids.filter((id, i) => ids.indexOf(id) !== i);

/** Kaynak ve iddia dosyalarının kendi içinde tutarlılığı */
export const validateResearch = (p: Project, issues: Issues) => {
  if (!p.sources || !p.claims) return;
  for (const d of new Set(dupes(p.sources.map((s) => s.id)))) issues.error(`Kaynak kimliği tekrar ediyor: ${d}`);
  for (const d of new Set(dupes(p.claims.map((c) => c.id)))) issues.error(`İddia kimliği tekrar ediyor: ${d}`);
  const sourceIds = new Set(p.sources.map((s) => s.id));
  for (const c of p.claims) {
    for (const sid of c.sourceIds) {
      if (!sourceIds.has(sid)) issues.error(`İddia ${c.id}: bilinmeyen kaynak ${sid}`);
    }
    if (c.status !== 'unverified' && c.sourceIds.length === 0) {
      issues.error(`İddia ${c.id} "${c.status}" olarak işaretli ama hiçbir kaynağa bağlı değil`);
    }
  }
  for (const s of p.sources) {
    if (s.publishedAt === 'undated') issues.warn(`Kaynak ${s.id}: yayın tarihi yok ("undated") — mümkünse tarihli bir kaynak tercih edin`);
  }
  const used = new Set(p.claims.flatMap((c) => c.sourceIds));
  for (const s of p.sources) if (!used.has(s.id)) issues.warn(`Kaynak ${s.id} hiçbir iddiada kullanılmıyor`);
};

/** Senaryonun araştırmaya, görsel lisanslarına ve kendi içine tutarlılığı */
export const validateScenario = (p: Project, issues: Issues) => {
  const s = p.scenario;
  if (!s) return;
  for (const d of new Set(dupes(s.scenes.map((x) => x.id)))) issues.error(`Sahne kimliği tekrar ediyor: ${d}`);
  for (const d of new Set(dupes(s.shorts.map((x) => x.id)))) issues.error(`Short kimliği tekrar ediyor: ${d}`);

  // İçerik doğruluğu: iddia bağlantıları
  const claims = new Map((p.claims ?? []).map((c) => [c.id, c]));
  for (const scene of s.scenes) {
    if (/\bTODO\b/.test(scene.narration ?? '') || /\bTODO\b/.test(scene.onScreenText ?? '')) {
      issues.error(`Sahne ${scene.id}: metin hâlâ TODO içeriyor`);
    }
    for (const cid of scene.claimIds ?? []) {
      const c = claims.get(cid);
      if (!c) issues.error(`Sahne ${scene.id}: bilinmeyen iddia ${cid}`);
      else if (c.status === 'unverified') issues.error(`Sahne ${scene.id}: ${cid} doğrulanmamış; senaryoda kullanılamaz`);
      else if (c.status === 'disputed')
        issues.warn(`Sahne ${scene.id}: ${cid} tartışmalı — anlatımda temkinli dil kullanıldığını kontrol edin`);
    }
    const factual = scene.type === 'narration' || scene.type === 'image';
    if (factual && scene.narration && !scene.claimIds?.length) {
      issues.warn(`Sahne ${scene.id}: anlatım hiçbir iddiaya bağlı değil (yalnızca geçiş/bağlam cümlesiyse sorun yok)`);
    }
    if (scene.type === 'quote' && !scene.onScreenText) issues.error(`Sahne ${scene.id}: quote sahnesinde onScreenText gerekli`);
  }

  // Görsel lisansları
  const manifest = new Map((p.assets?.assets ?? []).map((a) => [a.file, a]));
  for (const a of p.assets?.assets ?? []) {
    if (!existsSync(join(p.paths.dir, a.file))) issues.error(`assets/manifest.json: dosya yok: ${a.file}`);
    if (!NO_SOURCE_NEEDED.has(a.license) && !a.sourceUrl) issues.error(`${a.file}: ${a.license} lisansında sourceUrl gerekli`);
    if (ATTRIBUTION_REQUIRED.has(a.license) && !(a.attribution || a.author))
      issues.error(`${a.file}: ${a.license} lisansı atıf gerektirir (attribution veya author)`);
  }
  for (const scene of s.scenes) {
    const v = scene.visual;
    const needsVisual = (scene.type === 'narration' || scene.type === 'image') && scene.narration;
    if (needsVisual && !scene.visualBrief) {
      issues.warn(`Sahne ${scene.id}: visualBrief yok — ekranda ne görünmesi gerektiğini anlatımın konusuna göre yazın`);
    }
    if (needsVisual && (!v || v.kind === 'color')) {
      issues.warn(`Sahne ${scene.id}: konuyla ilgili görsel atanmamış (düz renk arka plan) — npm run hs -- visuals ${p.slug}`);
    }
    const src = visualSrc(v);
    if (!src) continue;
    if (!existsSync(join(p.paths.dir, src))) issues.error(`Sahne ${scene.id}: görsel dosyası yok: ${src}`);
    if (!manifest.has(src)) issues.error(`Sahne ${scene.id}: ${src} assets/manifest.json içinde kayıtlı değil (lisans bilgisi yok)`);
  }

  // Shorts
  const sceneIds = new Set(s.scenes.map((x) => x.id));
  for (const short of s.shorts) {
    for (const seg of short.segments) {
      if (!sceneIds.has(seg.sceneId)) issues.error(`Short ${short.id}: bilinmeyen sahne ${seg.sceneId}`);
    }
    try {
      const secs = timelineDuration(buildShortTimeline(s, p.audio, short)) / FPS;
      if (secs > SHORT_MAX_SECONDS) issues.error(`Short ${short.id}: ${secs.toFixed(1)} sn — üst sınır ${SHORT_MAX_SECONDS} sn`);
    } catch (e) {
      issues.error((e as Error).message);
    }
  }
};

export type AudioState = 'fresh' | 'missing' | 'stale';

/** Her anlatımlı sahnenin sesi güncel mi? */
export const audioStatus = (p: Project): {sceneId: string; state: AudioState}[] => {
  const s = p.scenario;
  if (!s) return [];
  const settings = voiceSettings(s, {allowMissingVoiceId: true});
  return s.scenes
    .filter((sc) => sc.narration)
    .map((sc) => {
      const entry = p.audio.scenes[sc.id];
      if (!entry || !existsSync(join(p.paths.dir, entry.file))) return {sceneId: sc.id, state: 'missing' as const};
      const h = voiceHash(sc.narration!, settings);
      return {sceneId: sc.id, state: entry.hash === h ? ('fresh' as const) : ('stale' as const)};
    });
};

/** Render için: güncel olmayan ses girdilerini kullanma (yanlış ses + yanlış süre olur). */
export const freshAudioManifest = (p: Project): AudioManifest => {
  const fresh = new Set(audioStatus(p).filter((a) => a.state === 'fresh').map((a) => a.sceneId));
  return {version: 1, scenes: Object.fromEntries(Object.entries(p.audio.scenes).filter(([id]) => fresh.has(id)))};
};

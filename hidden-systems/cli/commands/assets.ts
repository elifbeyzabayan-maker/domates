import {existsSync, readdirSync} from 'node:fs';
import {join} from 'node:path';
import {ATTRIBUTION_REQUIRED, type Asset} from '../../src/schema/assets';
import {visualSrc, type Scenario} from '../../src/schema/scenario';
import {CliError, Issues, log} from '../lib/log';
import {loadProject} from '../lib/project';
import {PROJECTS_DIR, OUT_DIR, readJson, writeJson, writeText} from '../lib/paths';
import {searchArchive} from '../lib/sources/archive';
import {searchCommons} from '../lib/sources/commons';
import {download} from '../lib/sources/download';
import {searchLoc, verifyLocRights} from '../lib/sources/loc';
import {searchNasa} from '../lib/sources/nasa';
import {searchPexels} from '../lib/sources/pexels';
import type {AssetCandidate} from '../lib/sources/types';

export type AssetSource = 'pexels' | 'commons' | 'nasa' | 'loc' | 'archive';
const SOURCES: Record<AssetSource, typeof searchPexels> = {
  pexels: searchPexels,
  commons: searchCommons,
  nasa: searchNasa,
  loc: searchLoc,
  archive: searchArchive,
};

const candidatesFile = (slug: string, sceneId: string, source: AssetSource) =>
  join(OUT_DIR, slug, 'candidates', `${sceneId}-${source}.json`);

const findScene = (scenario: Scenario, sceneId: string | undefined) => {
  if (!sceneId) throw new CliError('--scene <id> gerekli');
  const scene = scenario.scenes.find((s) => s.id === sceneId);
  if (!scene) throw new CliError(`Sahne yok: ${sceneId}`);
  return scene;
};

const loadScenario = (slug: string) => {
  const issues = new Issues();
  const p = loadProject(slug, issues);
  if (!p.scenario) {
    issues.print('Senaryo');
    throw new CliError('scenario.json okunamadı');
  }
  return p;
};

/**
 * assets search <slug> --scene <id> [--source nasa|loc|archive|pexels|commons] [--kind image|video] [--query "..."] [--limit 8]
 * Sorgu verilmezse sahnenin visualKeywords alanının ilki kullanılır.
 */
export const assetsSearch = async (
  slug: string,
  opts: {scene?: string; source?: string; kind?: string; query?: string; limit?: string},
) => {
  const p = loadScenario(slug);
  const scene = findScene(p.scenario!, opts.scene);
  // Varsayılan: kamu malı kaynak (NASA)
  const source = (opts.source ?? 'nasa') as AssetSource;
  if (!SOURCES[source]) throw new CliError(`Kaynak: ${Object.keys(SOURCES).join(', ')}`);
  const kind = opts.kind === 'video' ? 'video' : 'image';
  const query = opts.query ?? scene.visualKeywords?.[0];
  if (!query) throw new CliError(`Sorgu yok: --query verin ya da sahne ${scene.id} için visualKeywords yazın`);
  const limit = Number(opts.limit ?? 8);

  log.info(`Sahne ${scene.id} — brif: ${scene.visualBrief ?? '(yok)'}`);
  log.info(`Aranıyor: "${query}" · ${source} · ${kind}\n`);
  const results = await SOURCES[source]({query, kind, limit});
  writeJson(candidatesFile(slug, scene.id, source), {query, kind, createdAt: new Date().toISOString(), results});
  results.forEach((c, i) => {
    const dur = c.durationSeconds ? ` · ${c.durationSeconds} sn` : '';
    log.info(`[${i + 1}] ${c.kind} ${c.width}x${c.height}${dur} · ${c.license} · ${c.author}`);
    log.info(`    ${c.description.slice(0, 140)}`);
    log.info(`    ${c.pageUrl}`);
    if (c.restrictions) log.warn(`    Kısıtlama: ${c.restrictions}`);
    if (c.width < 1024 && c.kind === 'image') log.warn('    1024 px altında — tam ekranda bulanık görünebilir');
    if (c.verifyRightsAt) log.info('    Hak durumu eklenirken kaynağın sayfasından doğrulanacak');
  });
  if (!results.length) log.warn('Sonuç yok (lisansı/erişimi uygun olmayanlar elenir)');
  else log.info(`\nEklemek için: npm run hs -- assets add ${slug} --scene ${scene.id} --source ${source} --pick <no> [--assign]`);
  return true;
};

/**
 * assets add <slug> --scene <id> --source <src> --pick <n> [--depicts "..."] [--assign]
 * Adayı indirir, assets/manifest.json'a lisans bilgisiyle ekler; --assign ile sahnenin görseli yapar.
 */
export const assetsAdd = async (
  slug: string,
  opts: {scene?: string; source?: string; pick?: string; depicts?: string; assign?: boolean},
) => {
  const p = loadScenario(slug);
  const scene = findScene(p.scenario!, opts.scene);
  const source = (opts.source ?? 'nasa') as AssetSource;
  const file = candidatesFile(slug, scene.id, source);
  if (!existsSync(file)) throw new CliError(`Önce arama yapın: npm run hs -- assets search ${slug} --scene ${scene.id} --source ${source}`);
  const {results} = readJson(file) as {results: AssetCandidate[]};
  const n = Number(opts.pick);
  const c = results[n - 1];
  if (!c) throw new CliError(`--pick 1..${results.length} arasında olmalı`);

  let rightsNote: string | null = null;
  if (c.verifyRightsAt) {
    log.info('Hak durumu doğrulanıyor…');
    const rights = await verifyLocRights(c.verifyRightsAt);
    if (!rights.ok) throw new CliError(`Kullanılamaz — hak durumu: "${rights.text.slice(0, 200)}"`);
    log.ok(`Hak durumu: ${rights.text.slice(0, 120)}`);
    rightsNote = `hak durumu (kaynaktan): ${rights.text}`;
  }

  const rel = `assets/${c.kind === 'video' ? 'video' : 'images'}/${c.source}-${c.sourceId}.${c.ext}`;
  const {bytes, skipped} = await download(c.downloadUrl, join(p.paths.dir, rel));
  log.ok(`${skipped ? 'Zaten var' : 'İndirildi'}: ${rel} (${(bytes / 1e6).toFixed(1)} MB)`);

  const manifest = p.assets ?? {assets: []};
  const entry: Asset = {
    file: rel,
    sourceUrl: c.pageUrl,
    author: c.author,
    license: c.license,
    depicts: opts.depicts ?? c.description,
    attribution: c.attribution,
    notes: [
      `kaynak: ${c.source} #${c.sourceId}`,
      `indirildi: ${new Date().toISOString().slice(0, 10)}`,
      `${c.width}x${c.height}${c.durationSeconds ? `, ${c.durationSeconds} sn` : ''}`,
      opts.depicts ? null : 'depicts kaynağın açıklamasından alındı — doğrulayın',
      rightsNote,
      c.restrictions ? `KISITLAMA: ${c.restrictions}` : null,
    ]
      .filter(Boolean)
      .join('; '),
  };
  manifest.assets = [...manifest.assets.filter((a) => a.file !== rel), entry];
  writeJson(p.paths.assetManifest, manifest);
  log.ok(`Lisans kaydı: ${c.license}${ATTRIBUTION_REQUIRED.has(c.license) ? ` (atıf zorunlu: ${c.attribution})` : ''}`);
  if (c.restrictions) log.warn(`Kısıtlama var: ${c.restrictions} — kullanmadan önce kontrol edin`);
  if (!opts.depicts) log.warn('depicts kaynağın açıklamasından alındı; görsele bakıp --depicts ile düzeltin');

  if (opts.assign) {
    const scenario = readJson(p.paths.scenario) as Scenario;
    const target = scenario.scenes.find((s) => s.id === scene.id)!;
    target.visual =
      c.kind === 'video' ? {kind: 'video', src: rel} : {kind: 'image', src: rel, motion: 'zoom-in'};
    writeJson(p.paths.scenario, scenario);
    log.ok(`Sahne ${scene.id} görseli: ${rel}`);
  }
  return true;
};

const csv = (v: unknown) => {
  const s = String(v ?? '');
  return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
};

/** assets library — tüm projelerin görsellerini tek tabloda toplar (telif takibi). */
export const assetsLibrary = async () => {
  const slugs = existsSync(PROJECTS_DIR)
    ? readdirSync(PROJECTS_DIR, {withFileTypes: true}).filter((d) => d.isDirectory()).map((d) => d.name)
    : [];
  const rows: string[][] = [];
  let missingAttribution = 0;
  for (const slug of slugs) {
    const p = loadProject(slug, new Issues());
    const usedIn = new Map<string, string[]>();
    for (const s of p.scenario?.scenes ?? []) {
      const src = visualSrc(s.visual);
      if (src) usedIn.set(src, [...(usedIn.get(src) ?? []), s.id]);
    }
    for (const a of p.assets?.assets ?? []) {
      const needsAttr = ATTRIBUTION_REQUIRED.has(a.license);
      if (needsAttr && !(a.attribution || a.author)) missingAttribution++;
      const host = a.sourceUrl ? new URL(a.sourceUrl).hostname.replace(/^www\./, '') : a.license;
      rows.push([
        slug,
        a.file,
        host,
        a.license,
        needsAttr ? 'evet' : 'hayır',
        a.attribution ?? '',
        a.author ?? '',
        a.sourceUrl ?? '',
        (usedIn.get(a.file) ?? []).join(' ') || 'kullanılmıyor',
        a.depicts,
      ]);
    }
  }
  const header = ['proje', 'dosya', 'kaynak', 'lisans', 'atıf zorunlu', 'atıf metni', 'yazar', 'kaynak url', 'kullanıldığı sahneler', 'gösterdiği'];
  const out = join(OUT_DIR, 'asset-library.csv');
  writeText(out, [header, ...rows].map((r) => r.map(csv).join(',')).join('\n') + '\n');
  log.ok(`Görsel kütüphanesi: ${out} (${rows.length} varlık, ${slugs.length} proje)`);
  if (missingAttribution) log.warn(`${missingAttribution} varlıkta zorunlu atıf bilgisi eksik`);
  return missingAttribution === 0;
};

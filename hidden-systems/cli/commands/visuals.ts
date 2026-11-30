import {existsSync} from 'node:fs';
import {join} from 'node:path';
import {visualSrc} from '../../src/schema/scenario';
import {Issues, log} from '../lib/log';
import {loadProject} from '../lib/project';
import {writeText} from '../lib/paths';

/** Görsel aramak için önerilen, lisans bilgisi net kaynaklar. */
const SOURCES = [
  ['Wikimedia Commons', 'https://commons.wikimedia.org/w/index.php?search='],
  ['Pexels', 'https://www.pexels.com/search/'],
  ['Unsplash', 'https://unsplash.com/s/photos/'],
  ['NASA Images', 'https://images.nasa.gov/search?q='],
] as const;

/**
 * visuals <slug> — sahne sahne görsel listesi (shot list) üretir:
 * anlatım, görsel brifi, atanmış görsel ve onun gerçekte ne gösterdiği, lisans,
 * arama bağlantıları. Görseller anlatımın konusuna göre seçilir; bu liste bunun kontrolüdür.
 */
export const visuals = async (slug: string) => {
  const issues = new Issues();
  const p = loadProject(slug, issues);
  if (!p.scenario) {
    issues.print('Senaryo');
    return false;
  }
  const assets = new Map((p.assets?.assets ?? []).map((a) => [a.file, a]));
  const lines: string[] = [`# Görsel listesi — ${p.scenario.title}`, '', `Oluşturulma: ${new Date().toISOString().slice(0, 10)}`, ''];
  let missing = 0;
  let noBrief = 0;

  for (const scene of p.scenario.scenes) {
    const v = scene.visual;
    const src = visualSrc(v) ?? null;
    const generated = v && (v.kind === 'map' || v.kind === 'stat') && !src;
    const asset = src ? assets.get(src) : undefined;
    const needs = (scene.type === 'narration' || scene.type === 'image') && Boolean(scene.narration);
    let state: string;
    if (generated) state = `✅ kod ile üretilen ${v!.kind === 'map' ? 'harita (Natural Earth, kamu malı)' : 'rakam kartı'}`;
    else if (!src) state = needs ? '❌ görsel yok' : '— düz arka plan';
    else if (!existsSync(join(p.paths.dir, src))) state = '❌ dosya yok';
    else if (!asset) state = '❌ lisans kaydı yok';
    else state = '✅ atanmış — brif ile "gösterdiği" alanını karşılaştırın';
    if (state.startsWith('❌')) missing++;
    if (needs && !scene.visualBrief) noBrief++;

    lines.push(`## ${scene.id} · ${scene.type}`, '');
    if (scene.narration) lines.push(`**Anlatım:** ${scene.narration}`, '');
    if (scene.onScreenText) lines.push(`**Ekran metni:** ${scene.onScreenText}`, '');
    lines.push(`**Brif (ne görünmeli):** ${scene.visualBrief ?? (needs ? '⚠️ YAZILMAMIŞ' : '—')}`, '');
    lines.push(`**Durum:** ${state}`, '');
    if (src) lines.push(`**Dosya:** \`${src}\``, '');
    if (asset) {
      lines.push(`**Gösterdiği:** ${asset.depicts}`, '');
      lines.push(`**Lisans:** ${asset.license}${asset.sourceUrl ? ` · ${asset.sourceUrl}` : ''}${asset.author ? ` · ${asset.author}` : ''}`, '');
    }
    const kw = scene.visualKeywords ?? [];
    if (kw.length) {
      lines.push('**Ara:**');
      for (const k of kw) {
        lines.push(`- "${k}": ` + SOURCES.map(([name, url]) => `[${name}](${url}${encodeURIComponent(k)})`).join(' · '));
      }
      lines.push('');
    }
  }

  const out = join(p.paths.out, 'shot-list.md');
  writeText(out, lines.join('\n') + '\n');
  log.ok(`Görsel listesi: ${out}`);
  if (missing) log.warn(`${missing} sahnede görsel eksik veya lisanssız`);
  if (noBrief) log.warn(`${noBrief} anlatımlı sahnede görsel brifi yok`);
  if (!missing && !noBrief) log.ok('Tüm sahnelerin brifi ve lisanslı görseli var');
  return missing === 0;
};

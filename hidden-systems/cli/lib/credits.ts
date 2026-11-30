import type {AssetManifest} from '../../src/schema/assets';
import type {Claim, Source} from '../../src/schema/research';
import {visualSrc, type Scenario} from '../../src/schema/scenario';

/** YouTube açıklamasına yapıştırılacak kaynakça ve görsel atıfları. */
export const buildCredits = (
  scenario: Scenario,
  assets: AssetManifest,
  sources: Source[],
  claims: Claim[],
  opts: {sceneIds?: Set<string>; voice: string | null},
): string => {
  const {sceneIds} = opts;
  const scenes = scenario.scenes.filter((s) => !sceneIds || sceneIds.has(s.id));
  const usedFiles = new Set(scenes.flatMap((s) => visualSrc(s.visual) ?? []));
  const usedClaims = new Set(scenes.flatMap((s) => s.claimIds ?? []));
  const usedSources = new Set(claims.filter((c) => usedClaims.has(c.id)).flatMap((c) => c.sourceIds));

  const en = scenario.language.toLowerCase().startsWith('en');
  const t = en
    ? {sources: 'SOURCES', images: 'IMAGES', undated: 'n.d.', voice: 'Narration'}
    : {sources: 'KAYNAKLAR', images: 'GÖRSELLER', undated: 'tarihsiz', voice: 'Seslendirme'};
  const lines: string[] = [];
  const srcList = sources.filter((s) => usedSources.has(s.id));
  if (srcList.length) {
    lines.push(t.sources);
    for (const s of srcList) lines.push(`- ${s.title} — ${s.publisher} (${s.publishedAt === 'undated' ? t.undated : s.publishedAt}). ${s.url}`);
    lines.push('');
  }
  const assetList = assets.assets.filter((a) => usedFiles.has(a.file) && a.license !== 'own');
  if (assetList.length) {
    lines.push(t.images);
    for (const a of assetList) {
      const who = a.attribution ?? a.author ?? '';
      const parts = [who, a.license, a.sourceUrl].filter(Boolean);
      lines.push(`- ${parts.join(' · ')}`);
    }
    lines.push('');
  }
  if (opts.voice) lines.push(`${t.voice}: ${opts.voice}`);
  return lines.join('\n') + '\n';
};

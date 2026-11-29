import {mkdirSync} from 'node:fs';
import {join} from 'node:path';
import {Issues, log} from '../lib/log';
import {loadProject, projectExists, validateResearch} from '../lib/project';
import {projectPaths, writeIfMissing} from '../lib/paths';

const today = () => new Date().toISOString().slice(0, 10);

const NOTES = (title: string) => `# ${title}

## Ana soru
Bu video hangi soruya cevap veriyor?

## Notlar
- Her bilgi için sources.json'a kaynak ekleyin (URL, yayın tarihi, kaynak türü).
- Videoda gerçek olarak söylenecek her bilgiyi claims.json'a iddia olarak yazın ve kaynağına bağlayın.
- Doğrulanmamış bilgiler "unverified" kalır ve senaryoda kullanılamaz.
`;

/**
 * research <slug> — proje iskeletini kurar (yoksa); varsa araştırma dosyalarını doğrular.
 */
export const research = async (slug: string, opts: {title?: string}) => {
  const created = !projectExists(slug);
  const p = projectPaths(slug);
  for (const d of ['research', 'audio', 'assets/images', 'assets/video', 'assets/animations']) {
    mkdirSync(join(p.dir, d), {recursive: true});
  }
  const made = [
    writeIfMissing(p.notes, NOTES(opts.title ?? slug)) && 'research/notes.md',
    writeIfMissing(
      p.sources,
      JSON.stringify(
        {
          sources: [
            {
              id: 'src-ornek',
              url: 'https://example.org/makale',
              title: 'Kaynak başlığı',
              publisher: 'Yayıncı',
              publishedAt: '2025-01-01',
              accessedAt: today(),
              type: 'news',
              notes: 'Bu örneği gerçek kaynakla değiştirin',
            },
          ],
        },
        null,
        2,
      ) + '\n',
    ) && 'research/sources.json',
    writeIfMissing(
      p.claims,
      JSON.stringify(
        {claims: [{id: 'c-ornek', text: 'Kaynakla desteklenen bir bilgi.', sourceIds: ['src-ornek'], status: 'unverified'}]},
        null,
        2,
      ) + '\n',
    ) && 'research/claims.json',
    writeIfMissing(p.assetManifest, JSON.stringify({assets: []}, null, 2) + '\n') && 'assets/manifest.json',
  ].filter(Boolean);

  if (created) log.ok(`Proje oluşturuldu: ${p.dir}`);
  for (const f of made) log.ok(`Oluşturuldu: ${f}`);

  const issues = new Issues();
  const project = loadProject(slug, issues, {scenario: false});
  validateResearch(project, issues);
  const claims = project.claims ?? [];
  log.step('Araştırma özeti');
  log.info(`  Kaynak: ${project.sources?.length ?? 0}`);
  log.info(
    `  İddia: ${claims.length} (desteklenen ${claims.filter((c) => c.status === 'supported').length}, ` +
      `tartışmalı ${claims.filter((c) => c.status === 'disputed').length}, ` +
      `doğrulanmamış ${claims.filter((c) => c.status === 'unverified').length})`,
  );
  issues.print('Araştırma doğrulaması');
  return issues.errors.length === 0;
};

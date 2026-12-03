import {existsSync} from 'node:fs';
import type {Scenario} from '../../src/schema/scenario';
import {Issues, log} from '../lib/log';
import {loadProject, validateResearch, validateScenario} from '../lib/project';
import {projectPaths, writeJson} from '../lib/paths';

/**
 * script <slug> — senaryo yoksa araştırmadaki kullanılabilir iddialardan bir taslak üretir;
 * varsa senaryoyu şemaya, araştırmaya ve görsel lisanslarına göre doğrular.
 */
export const script = async (slug: string, opts: {title?: string}) => {
  const p = projectPaths(slug);
  const pre = new Issues();
  const project = loadProject(slug, pre, {scenario: false});

  if (!existsSync(p.scenario)) {
    const usable = (project.claims ?? []).filter((c) => c.status !== 'unverified');
    const draft: Scenario = {
      id: slug,
      title: opts.title ?? slug,
      language: 'tr',
      voice: {provider: 'fish-audio'},
      scenes: [
        {id: 's01', type: 'title', onScreenText: opts.title ?? slug, durationInSeconds: 5},
        ...usable.map((c, i) => ({
          id: `s${String(i + 2).padStart(2, '0')}`,
          type: 'narration' as const,
          // Taslak: iddia metni başlangıç noktasıdır, anlatım diline çevrilmelidir.
          narration: `TODO ${c.text}`,
          claimIds: [c.id],
          visual: {kind: 'color' as const},
        })),
      ],
      shorts: [],
    };
    writeJson(p.scenario, draft);
    log.ok(`Taslak senaryo yazıldı: ${p.scenario} (${usable.length} iddiadan)`);
    if (!usable.length) log.warn('Kullanılabilir (supported/disputed) iddia yok — önce araştırmayı tamamlayın');
    log.info('  Anlatımlardaki "TODO" işaretlerini kaldırıp metni düzenleyin; TODO kalan senaryo render edilemez.');
  }

  const issues = new Issues();
  const full = loadProject(slug, issues);
  validateResearch(full, issues);
  validateScenario(full, issues);
  if (full.scenario) {
    log.step('Senaryo özeti');
    log.info(`  Sahne: ${full.scenario.scenes.length}, Short: ${full.scenario.shorts.length}`);
  }
  issues.print('Senaryo doğrulaması');
  return issues.errors.length === 0;
};

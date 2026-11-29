import {existsSync, readdirSync} from 'node:fs';
import {join} from 'node:path';
import {Issues, bold, dim, green, log, red, yellow} from '../lib/log';
import {audioStatus, loadProject, validateResearch, validateScenario} from '../lib/project';
import {PROJECTS_DIR, readJson} from '../lib/paths';
import type {QcReport} from '../lib/qc';

const mark = (state: 'ok' | 'warn' | 'todo' | 'fail') =>
  state === 'ok' ? green('✓') : state === 'warn' ? yellow('!') : state === 'fail' ? red('✗') : dim('·');

/** status [slug] — projelerin hangi aşamada olduğunu gösterir. */
export const status = async (slug?: string) => {
  const slugs = slug
    ? [slug]
    : existsSync(PROJECTS_DIR)
      ? readdirSync(PROJECTS_DIR, {withFileTypes: true}).filter((d) => d.isDirectory()).map((d) => d.name)
      : [];
  if (!slugs.length) {
    log.info('Henüz proje yok. Başlamak için: npm run hs -- research <slug>');
    return true;
  }
  for (const s of slugs) {
    const rIssues = new Issues();
    const p = loadProject(s, rIssues, {scenario: false});
    validateResearch(p, rIssues);
    const sIssues = new Issues();
    const full = loadProject(s, sIssues);
    validateScenario(full, sIssues);
    const audio = audioStatus(full);
    const fresh = audio.filter((a) => a.state === 'fresh').length;
    const qc = (f: string) => (existsSync(f) ? (readJson(f) as QcReport).status : null);
    const mainQc = qc(join(full.paths.out, 'qc-main.json'));
    const shorts = full.scenario?.shorts ?? [];
    const shortQc = shorts.map((sh) => qc(join(full.paths.shortsDir, `qc-${sh.id}.json`)));

    const st = (errors: number, warns: number) => (errors ? 'fail' : warns ? 'warn' : 'ok') as 'fail' | 'warn' | 'ok';
    const qcState = (q: string | null) => (q === 'pass' ? 'ok' : q === 'warn' ? 'warn' : q === 'fail' ? 'fail' : 'todo');

    log.info(`\n${bold(s)}${full.scenario ? dim(` — ${full.scenario.title}`) : ''}`);
    log.info(`  ${mark(st(rIssues.errors.length, rIssues.warnings.length))} Araştırma  ${p.sources?.length ?? 0} kaynak, ${p.claims?.length ?? 0} iddia`);
    log.info(
      `  ${full.scenario ? mark(st(sIssues.errors.length, sIssues.warnings.length)) : mark('todo')} Senaryo    ` +
        (full.scenario ? `${full.scenario.scenes.length} sahne, ${sIssues.errors.length} hata, ${sIssues.warnings.length} uyarı` : 'yok'),
    );
    log.info(`  ${mark(audio.length === 0 ? 'todo' : fresh === audio.length ? 'ok' : 'warn')} Ses        ${fresh}/${audio.length} güncel`);
    log.info(`  ${mark(qcState(mainQc))} Ana video  ${mainQc ?? 'render edilmedi'}`);
    log.info(
      `  ${mark(shorts.length === 0 ? 'todo' : shortQc.every((q) => q === 'pass') ? 'ok' : shortQc.some((q) => q === 'fail') ? 'fail' : 'warn')} Shorts     ` +
        (shorts.length ? shorts.map((sh, i) => `${sh.id}: ${shortQc[i] ?? '—'}`).join(', ') : 'tanımlı değil'),
    );
  }
  return true;
};

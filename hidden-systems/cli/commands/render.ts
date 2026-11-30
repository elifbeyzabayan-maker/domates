import {existsSync} from 'node:fs';
import {join} from 'node:path';
import type {ShortProps, VideoProps} from '../../src/compositions/props';
import {toSrt} from '../../src/lib/captions';
import {FPS, MAIN_SIZE, SHORT_SIZE, buildShortTimeline, buildTimeline, timelineDuration} from '../../src/lib/timing';
import type {AudioManifest} from '../../src/schema/audio';
import type {Scenario, ShortSpec} from '../../src/schema/scenario';
import {buildCredits} from '../lib/credits';
import {CliError, Issues, log} from '../lib/log';
import {audioStatus, freshAudioManifest, loadProject, validateResearch, validateScenario, type Project} from '../lib/project';
import {printQc, runQc} from '../lib/qc';
import {isUpToDate, markRendered, render, renderKey, type RenderJob} from '../lib/renderer';
import {mainCues, mainWindows, shortCues, shortWindows} from '../lib/subtitles';
import {writeText} from '../lib/paths';
import {providerLabel, voiceSettings} from '../lib/voice-hash';

const voiceCredit = (scenario: Scenario, used: boolean) =>
  used ? providerLabel(scenario.voice?.provider ?? 'fish-audio') : null;

export type RenderOptions = {draft?: boolean; force?: boolean; only?: string};

/** Render öncesi tüm kontroller. Hata varsa render başlamaz. */
const prepare = (slug: string, opts: RenderOptions) => {
  const issues = new Issues();
  const p = loadProject(slug, issues);
  validateResearch(p, issues);
  validateScenario(p, issues);
  if (p.scenario?.voice?.provider === 'espeak' && voiceSettings(p.scenario).model.endsWith('missing')) {
    issues.error('espeak-ng kurulu değil — sesler doğrulanamıyor. Kurulum: bash scripts/setup.sh (veya apt-get install espeak-ng)');
  }
  for (const a of audioStatus(p)) {
    if (a.state === 'fresh') continue;
    const msg =
      a.state === 'stale'
        ? `Sahne ${a.sceneId}: ses güncel değil (metin veya ses ayarı değişmiş) — npm run hs -- voice ${slug}`
        : `Sahne ${a.sceneId}: ses yok — npm run hs -- voice ${slug}`;
    if (opts.draft) issues.warn(`${msg} [taslak: sessiz render]`);
    else issues.error(msg);
  }
  issues.print('Render öncesi kontrol');
  if (issues.errors.length || !p.scenario) {
    throw new CliError(opts.draft ? 'Render iptal edildi' : 'Render iptal edildi (sesi olmadan denemek için: --draft)');
  }
  return {project: p, scenario: p.scenario, audio: freshAudioManifest(p)};
};

const inputFiles = (scenario: Scenario, audio: AudioManifest, sceneIds: Set<string>) => [
  ...scenario.scenes.flatMap((s) => (sceneIds.has(s.id) && s.visual && s.visual.kind !== 'color' ? [s.visual.src] : [])),
  ...Object.entries(audio.scenes).flatMap(([id, e]) => (sceneIds.has(id) ? [e.file] : [])),
];

const runJob = async (p: Project, job: RenderJob, force: boolean) => {
  const key = renderKey(job);
  if (!force && isUpToDate(p.paths.renderCache, job, key)) {
    log.ok(`Değişiklik yok, render atlandı: ${job.output}`);
    return;
  }
  log.step(`Render: ${job.compositionId} → ${job.output}`);
  await render(job);
  markRendered(p.paths.renderCache, job, key);
  log.ok(`Yazıldı: ${job.output}`);
};

export const renderMain = async (slug: string, opts: RenderOptions) => {
  const {project: p, scenario, audio} = prepare(slug, opts);
  const timeline = buildTimeline(scenario, audio);
  const ids = new Set(scenario.scenes.map((s) => s.id));
  const props: VideoProps = {scenario, audio};

  await runJob(
    p,
    {compositionId: 'Main', inputProps: props, output: p.paths.mainVideo, inputFiles: inputFiles(scenario, audio, ids), publicDir: p.paths.dir},
    Boolean(opts.force),
  );

  writeText(p.paths.mainSrt, toSrt(mainCues(timeline)));
  writeText(
    p.paths.credits,
    buildCredits(scenario, p.assets!, p.sources ?? [], p.claims ?? [], {voice: voiceCredit(scenario, Object.keys(audio.scenes).length > 0)}),
  );
  log.ok(`Altyazı: ${p.paths.mainSrt}`);
  log.ok(`Kaynakça/atıflar: ${p.paths.credits}`);

  const report = runQc(
    p.paths.mainVideo,
    {
      ...MAIN_SIZE,
      fps: FPS,
      durationInSeconds: timelineDuration(timeline) / FPS,
      narration: mainWindows(timeline),
      srtFile: p.paths.mainSrt,
      draft: Boolean(opts.draft),
    },
    join(p.paths.out, 'qc-main.json'),
  );
  printQc(report);
  return report.status !== 'fail';
};

export const renderShorts = async (slug: string, opts: RenderOptions) => {
  const {project: p, scenario, audio} = prepare(slug, opts);
  const shorts: ShortSpec[] = scenario.shorts.filter((s) => !opts.only || s.id === opts.only);
  if (!shorts.length) {
    throw new CliError(opts.only ? `Short bulunamadı: ${opts.only}` : 'scenario.json içinde "shorts" tanımı yok');
  }
  let ok = true;
  for (const short of shorts) {
    const timeline = buildShortTimeline(scenario, audio, short);
    const ids = new Set(short.segments.map((s) => s.sceneId));
    const output = join(p.paths.shortsDir, `${short.id}.mp4`);
    const srt = join(p.paths.shortsDir, `${short.id}.srt`);
    const props: ShortProps = {scenario, audio, shortId: short.id};

    await runJob(
      p,
      {compositionId: 'Short', inputProps: props, output, inputFiles: inputFiles(scenario, audio, ids), publicDir: p.paths.dir},
      Boolean(opts.force),
    );
    writeText(srt, toSrt(shortCues(timeline)));
    writeText(
      join(p.paths.shortsDir, `${short.id}-credits.txt`),
      buildCredits(scenario, p.assets!, p.sources ?? [], p.claims ?? [], {
        sceneIds: ids,
        voice: voiceCredit(scenario, [...ids].some((id) => audio.scenes[id])),
      }),
    );

    const report = runQc(
      output,
      {
        ...SHORT_SIZE,
        fps: FPS,
        durationInSeconds: timelineDuration(timeline) / FPS,
        narration: shortWindows(timeline),
        srtFile: srt,
        draft: Boolean(opts.draft),
      },
      join(p.paths.shortsDir, `qc-${short.id}.json`),
    );
    printQc(report);
    ok &&= report.status !== 'fail';
  }
  return ok;
};

/** Mevcut çıktılar için kalite kontrolünü yeniden çalıştırır (render yapmadan). */
export const qcOnly = (slug: string, opts: {draft?: boolean}) => {
  const issues = new Issues();
  const p = loadProject(slug, issues);
  if (!p.scenario) {
    issues.print('Senaryo');
    return false;
  }
  const audio = freshAudioManifest(p);
  const draft = Boolean(opts.draft);
  let ok = true;
  let any = false;
  if (existsSync(p.paths.mainVideo)) {
    any = true;
    const timeline = buildTimeline(p.scenario, audio);
    const r = runQc(
      p.paths.mainVideo,
      {...MAIN_SIZE, fps: FPS, durationInSeconds: timelineDuration(timeline) / FPS, narration: mainWindows(timeline), srtFile: p.paths.mainSrt, draft},
      join(p.paths.out, 'qc-main.json'),
    );
    printQc(r);
    ok &&= r.status !== 'fail';
  }
  for (const short of p.scenario.shorts) {
    const output = join(p.paths.shortsDir, `${short.id}.mp4`);
    if (!existsSync(output)) continue;
    any = true;
    const timeline = buildShortTimeline(p.scenario, audio, short);
    const r = runQc(
      output,
      {
        ...SHORT_SIZE,
        fps: FPS,
        durationInSeconds: timelineDuration(timeline) / FPS,
        narration: shortWindows(timeline),
        srtFile: join(p.paths.shortsDir, `${short.id}.srt`),
        draft,
      },
      join(p.paths.shortsDir, `qc-${short.id}.json`),
    );
    printQc(r);
    ok &&= r.status !== 'fail';
  }
  if (!any) throw new CliError(`Kontrol edilecek çıktı yok: ${p.paths.out}`);
  return ok;
};

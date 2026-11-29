import {existsSync, readFileSync} from 'node:fs';
import type {NarrationWindow} from './subtitles';
import {detectSilence, probe} from './media';
import {log} from './log';
import {writeJson} from './paths';

export type CheckStatus = 'pass' | 'warn' | 'fail';
export type Check = {name: string; status: CheckStatus; detail: string};
export type QcReport = {
  file: string;
  createdAt: string;
  status: CheckStatus;
  draft: boolean;
  checks: Check[];
};

export type QcExpectation = {
  width: number;
  height: number;
  fps: number;
  durationInSeconds: number;
  /** Anlatımın olması gereken aralıklar; boşsa ses/altyazı kontrolü yapılmaz. */
  narration: NarrationWindow[];
  srtFile?: string;
  /** Taslak render: eksik ses hata değil uyarıdır. */
  draft: boolean;
};

const DURATION_TOLERANCE = 0.5;
/** Anlatım aralığı içinde bundan uzun sessizlik hata sayılır. */
const MAX_SILENCE_IN_SPEECH = 1.5;

const parseSrt = (text: string) =>
  text
    .split(/\n\s*\n/)
    .map((block) => block.trim().split('\n'))
    .filter((l) => l.length >= 3)
    .map((l) => {
      const m = l[1].match(/(\d+):(\d+):(\d+),(\d+) --> (\d+):(\d+):(\d+),(\d+)/);
      const t = (h: string, mi: string, s: string, ms: string) => +h * 3600 + +mi * 60 + +s + +ms / 1000;
      return m ? {start: t(m[1], m[2], m[3], m[4]), end: t(m[5], m[6], m[7], m[8]), text: l.slice(2).join(' ')} : null;
    })
    .filter((c): c is {start: number; end: number; text: string} => c !== null);

export const runQc = (file: string, exp: QcExpectation, reportFile: string): QcReport => {
  const checks: Check[] = [];
  const add = (name: string, status: CheckStatus, detail: string) => checks.push({name, status, detail});

  if (!existsSync(file)) {
    add('dosya', 'fail', `Çıktı yok: ${file}`);
  } else {
    const p = probe(file);

    // Çözünürlük ve FPS
    add(
      'çözünürlük',
      p.width === exp.width && p.height === exp.height ? 'pass' : 'fail',
      `${p.width}x${p.height} (beklenen ${exp.width}x${exp.height})`,
    );
    add('fps', p.fps !== null && Math.abs(p.fps - exp.fps) < 0.01 ? 'pass' : 'fail', `${p.fps} (beklenen ${exp.fps})`);

    // Süre
    const diff = Math.abs(p.durationInSeconds - exp.durationInSeconds);
    add(
      'süre',
      diff <= DURATION_TOLERANCE ? 'pass' : 'fail',
      `${p.durationInSeconds.toFixed(2)} sn (beklenen ${exp.durationInSeconds.toFixed(2)} ± ${DURATION_TOLERANCE})`,
    );

    // Ses
    if (!p.hasAudio) {
      add('ses kanalı', 'fail', 'Videoda ses kanalı yok');
    } else {
      add('ses kanalı', 'pass', 'Var');
      if (exp.narration.length > 0) {
        const missing = exp.narration.filter((w) => !w.hasAudio).map((w) => w.sceneId);
        if (missing.length) {
          add('anlatım sesi', exp.draft ? 'warn' : 'fail', `Sesi olmayan sahneler: ${missing.join(', ')}`);
        }
        const silences = detectSilence(file, MAX_SILENCE_IN_SPEECH);
        const bad = exp.narration
          .filter((w) => w.hasAudio)
          .flatMap((w) =>
            silences
              .filter((s) => Math.min(s.end, w.end) - Math.max(s.start, w.start) >= MAX_SILENCE_IN_SPEECH)
              .map((s) => `${w.sceneId} (${s.start.toFixed(1)}–${s.end.toFixed(1)} sn)`),
          );
        add(
          'sessizlik',
          bad.length ? 'fail' : 'pass',
          bad.length ? `Anlatım sırasında sessizlik: ${bad.join(', ')}` : `Anlatım aralıklarında ${MAX_SILENCE_IN_SPEECH} sn'den uzun sessizlik yok`,
        );
      }
    }

    // Altyazı
    if (exp.narration.length > 0) {
      if (!exp.srtFile || !existsSync(exp.srtFile)) {
        add('altyazı', 'fail', '.srt dosyası yok');
      } else {
        const cues = parseSrt(readFileSync(exp.srtFile, 'utf8'));
        const uncovered = exp.narration
          .filter((w) => !cues.some((c) => c.end > w.start && c.start < w.end))
          .map((w) => w.sceneId);
        const overflow = cues.filter((c) => c.end > p.durationInSeconds + 0.05).length;
        const status: CheckStatus = uncovered.length || overflow ? 'fail' : 'pass';
        const parts = [`${cues.length} satır`];
        if (uncovered.length) parts.push(`altyazısı olmayan sahneler: ${uncovered.join(', ')}`);
        if (overflow) parts.push(`${overflow} satır video bitiminden sonra`);
        add('altyazı', status, parts.join('; '));
      }
    }
  }

  const status: CheckStatus = checks.some((c) => c.status === 'fail')
    ? 'fail'
    : checks.some((c) => c.status === 'warn')
      ? 'warn'
      : 'pass';
  const report: QcReport = {file, createdAt: new Date().toISOString(), status, draft: exp.draft, checks};
  writeJson(reportFile, report);
  return report;
};

export const printQc = (r: QcReport) => {
  log.step(`Kalite kontrol: ${r.file}`);
  for (const c of r.checks) {
    const fn = c.status === 'pass' ? log.ok : c.status === 'warn' ? log.warn : log.error;
    fn(`${c.name}: ${c.detail}`);
  }
  const summary = r.status === 'pass' ? 'GEÇTİ' : r.status === 'warn' ? 'UYARILARLA GEÇTİ' : 'BAŞARISIZ';
  (r.status === 'fail' ? log.error : r.status === 'warn' ? log.warn : log.ok)(`Sonuç: ${summary}`);
};

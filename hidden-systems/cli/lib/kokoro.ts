import {spawnSync} from 'node:child_process';
import {existsSync, mkdtempSync, readFileSync, rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {dirname, join, resolve} from 'node:path';
import {fileURLToPath} from 'node:url';
import type {WordTiming} from '../../src/schema/audio';
import {CliError} from './log';
import {encodeMp3} from './media';

/**
 * Kokoro-82M — açık kaynak (Apache 2.0), yerel, ücretsiz TTS. Ticari kullanım serbest.
 * Kurulum: scripts/setup-kokoro.sh (model + Python ortamı `.kokoro/` altına).
 * Doğallık katmanı Python `humanizer/` paketidir (prosodi planı → sentez → son işleme → QC); bkz. docs/humanizer.md.
 */
const HERE = dirname(fileURLToPath(import.meta.url));

export const DEFAULT_KOKORO_VOICE = 'bm_george';
/** Humanizer mantığı değişince sürümü artır: önbellek özeti değişir, sesler yeniden üretilir. */
export const KOKORO_MODEL = 'kokoro-v1.0+humanizer-3';

const kokoroDir = () => resolve(process.env.KOKORO_DIR?.trim() || join(HERE, '..', '..', '.kokoro'));

export const kokoroReady = (): boolean => {
  const d = kokoroDir();
  return ['kokoro-v1.0.onnx', 'voices-v1.0.bin', 'venv/bin/python'].every((f) => existsSync(join(d, f)));
};

export type HumanizeOptions = {
  /** hangry = kokoroTTS server (KOKOROTTS_URL), local = in-process kokoro-onnx, auto = server if reachable */
  engine?: 'auto' | 'hangry' | 'local';
  /** false = plain Kokoro (no prosody plan, no post-processing) */
  enabled?: boolean;
  breaths?: boolean;
};

/**
 * Sesi `humanizer` hattıyla üretir: prosodi planı → parça parça sentez → son işleme → QC.
 * Her sahnenin işi `jobDir` altında kalır (original.wav, processed.wav, plan/qc/report.json).
 */
export const synthesizeKokoro = (
  text: string,
  voice: string,
  speed = 1,
  jobDir: string,
  h: HumanizeOptions = {},
): {audio: Buffer; words: WordTiming[]; qc: string; engine: string} => {
  const d = kokoroDir();
  if (!kokoroReady()) throw new CliError(`Kokoro kurulu değil (${d}). Kurulum: bash scripts/setup-kokoro.sh`);
  const enabled = h.enabled !== false;
  const r = spawnSync(join(d, 'venv/bin/python'), ['-s', '-m', 'humanizer.cli', 'narrate'], {
    cwd: join(HERE, '..', '..'),
    env: {...process.env, KOKORO_DIR: d},
    input: JSON.stringify({
      text,
      voice,
      speed,
      out_dir: jobDir,
      engine: !h.engine || h.engine === 'auto' ? null : h.engine,
      plain: !enabled,
      // plain: only loudness normalisation (what the approved listening sample had); no EQ, compression, gain shaping or pause edits
      postprocess: true,
      post: enabled ? {breaths: Boolean(h.breaths)} : {eq_compress: false, volume_shaping: false, breaths: false, max_pause_ms: 10000},
    }),
    encoding: 'utf8',
    maxBuffer: 64 * 1024 * 1024,
  });
  if (r.status !== 0) throw new CliError(`Kokoro/humanizer başarısız: ${r.stderr?.slice(-800)}`);
  const out = JSON.parse(r.stdout) as {words: WordTiming[]; qc: string; engine: string};
  const tmp = mkdtempSync(join(tmpdir(), 'hs-kokoro-'));
  try {
    const mp3 = join(tmp, 'out.mp3');
    encodeMp3(join(jobDir, 'processed.wav'), mp3);
    return {audio: readFileSync(mp3), words: out.words, qc: out.qc, engine: out.engine};
  } finally {
    rmSync(tmp, {recursive: true, force: true});
  }
};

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
 * Doğallık için metin ifade parçalarına bölünüp ayrı üretilir ve noktalamaya göre duraklamayla birleştirilir
 * (`cli/py/kokoro_narrate.py`).
 */
const HERE = dirname(fileURLToPath(import.meta.url));

export const DEFAULT_KOKORO_VOICE = 'bm_george';
export const KOKORO_MODEL = 'kokoro-v1.0+narrate-2';

const kokoroDir = () => resolve(process.env.KOKORO_DIR?.trim() || join(HERE, '..', '..', '.kokoro'));

export const kokoroReady = (): boolean => {
  const d = kokoroDir();
  return ['kokoro-v1.0.onnx', 'voices-v1.0.bin', 'venv/bin/python'].every((f) => existsSync(join(d, f)));
};

export const synthesizeKokoro = (text: string, voice: string, speed = 1): {audio: Buffer; words: WordTiming[]} => {
  const d = kokoroDir();
  if (!kokoroReady()) throw new CliError(`Kokoro kurulu değil (${d}). Kurulum: bash scripts/setup-kokoro.sh`);
  const tmp = mkdtempSync(join(tmpdir(), 'hs-kokoro-'));
  try {
    const wav = join(tmp, 'out.wav');
    const mp3 = join(tmp, 'out.mp3');
    const lang = voice.startsWith('b') ? 'en-gb' : 'en-us';
    const r = spawnSync(join(d, 'venv/bin/python'), ['-I', join(HERE, '..', 'py', 'kokoro_narrate.py')], {
      input: JSON.stringify({text, voice, speed, lang, out: wav, model: join(d, 'kokoro-v1.0.onnx'), voices: join(d, 'voices-v1.0.bin')}),
      encoding: 'utf8',
      maxBuffer: 64 * 1024 * 1024,
    });
    if (r.status !== 0) throw new CliError(`Kokoro başarısız: ${r.stderr?.slice(-800)}`);
    const out = JSON.parse(r.stdout) as {words: WordTiming[]};
    encodeMp3(wav, mp3);
    return {audio: readFileSync(mp3), words: out.words};
  } finally {
    rmSync(tmp, {recursive: true, force: true});
  }
};

import {spawnSync} from 'node:child_process';
import {mkdtempSync, readFileSync, rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {CliError} from './log';
import {encodeMp3} from './media';

/**
 * eSpeak NG — ücretsiz, açık kaynak, yerel çalışan TTS (API/hesap yok).
 * Kurulum: apt-get install espeak-ng  (macOS: brew install espeak-ng)
 * Ses kalitesi robotiktir; taslak ve zamanlama denemeleri için uygundur.
 */
export const DEFAULT_ESPEAK_VOICE = 'tr+m3';
/** speed = 1 iken dakikadaki kelime sayısı */
const BASE_WPM = 160;

export const espeakVersion = (): string => {
  const r = spawnSync('espeak-ng', ['--version'], {encoding: 'utf8'});
  if (r.error || r.status !== 0) {
    throw new CliError('espeak-ng bulunamadı. Kurulum: apt-get install espeak-ng (macOS: brew install espeak-ng)');
  }
  return r.stdout.match(/eSpeak NG text-to-speech: ([\d.]+)/)?.[1] ?? 'unknown';
};

export const synthesizeEspeak = (text: string, voice: string, speed = 1): Buffer => {
  espeakVersion();
  const dir = mkdtempSync(join(tmpdir(), 'hs-espeak-'));
  try {
    const wav = join(dir, 'out.wav');
    const mp3 = join(dir, 'out.mp3');
    const r = spawnSync('espeak-ng', ['-v', voice, '-s', String(Math.round(BASE_WPM * speed)), '--stdin', '-w', wav], {
      input: text,
      encoding: 'utf8',
    });
    if (r.status !== 0) throw new CliError(`espeak-ng başarısız: ${r.stderr}`);
    encodeMp3(wav, mp3);
    return readFileSync(mp3);
  } finally {
    rmSync(dir, {recursive: true, force: true});
  }
};

import {execFileSync, spawnSync} from 'node:child_process';
import {existsSync} from 'node:fs';
import {join} from 'node:path';
import {ROOT} from './paths';

/**
 * ffprobe/ffmpeg: sistemde varsa onu, yoksa Remotion'ın paketlediği ikiliyi kullanır
 * (`remotion ffprobe` / `remotion ffmpeg`). Ek paket gerekmez.
 */
const resolveTool = (name: 'ffprobe' | 'ffmpeg'): [string, string[]] => {
  const which = spawnSync('which', [name], {encoding: 'utf8'});
  if (which.status === 0 && which.stdout.trim()) return [which.stdout.trim(), []];
  const remotionBin = join(ROOT, 'node_modules', '.bin', 'remotion');
  if (existsSync(remotionBin)) return [remotionBin, [name]];
  throw new Error(`${name} bulunamadı`);
};

const run = (name: 'ffprobe' | 'ffmpeg', args: string[]) => {
  const [cmd, prefix] = resolveTool(name);
  return spawnSync(cmd, [...prefix, ...args], {encoding: 'utf8', maxBuffer: 64 * 1024 * 1024});
};

export type ProbeResult = {
  width: number | null;
  height: number | null;
  fps: number | null;
  durationInSeconds: number;
  hasAudio: boolean;
  hasVideo: boolean;
};

export const probe = (file: string): ProbeResult => {
  const r = run('ffprobe', ['-v', 'error', '-print_format', 'json', '-show_streams', '-show_format', file]);
  if (r.status !== 0) throw new Error(`ffprobe başarısız: ${r.stderr}`);
  const data = JSON.parse(r.stdout) as {
    streams: {codec_type: string; width?: number; height?: number; r_frame_rate?: string}[];
    format: {duration?: string};
  };
  const v = data.streams.find((s) => s.codec_type === 'video');
  const fpsParts = v?.r_frame_rate?.split('/').map(Number);
  return {
    width: v?.width ?? null,
    height: v?.height ?? null,
    fps: fpsParts && fpsParts[1] ? fpsParts[0] / fpsParts[1] : null,
    durationInSeconds: Number(data.format.duration ?? 0),
    hasAudio: data.streams.some((s) => s.codec_type === 'audio'),
    hasVideo: Boolean(v),
  };
};

export const audioDuration = (file: string) => probe(file).durationInSeconds;

/** Sessiz aralıklar (saniye). */
export const detectSilence = (file: string, minSeconds: number, noiseDb = -50): {start: number; end: number}[] => {
  const r = run('ffmpeg', ['-hide_banner', '-nostats', '-i', file, '-af', `silencedetect=n=${noiseDb}dB:d=${minSeconds}`, '-f', 'null', '-']);
  const out: {start: number; end: number}[] = [];
  let start: number | null = null;
  for (const line of r.stderr.split('\n')) {
    const s = line.match(/silence_start: ([\d.]+)/);
    const e = line.match(/silence_end: ([\d.]+)/);
    if (s) start = Number(s[1]);
    if (e && start !== null) {
      out.push({start, end: Number(e[1])});
      start = null;
    }
  }
  if (start !== null) out.push({start, end: probe(file).durationInSeconds});
  return out;
};

export const toolVersion = (name: 'ffprobe' | 'ffmpeg') => {
  const [cmd, prefix] = resolveTool(name);
  return execFileSync(cmd, [...prefix, '-version'], {encoding: 'utf8'}).split('\n')[0];
};

/** WAV → MP3 (44.1 kHz, 192 kbps, ses seviyesi normalize). */
export const encodeMp3 = (input: string, output: string) => {
  const r = run('ffmpeg', ['-hide_banner', '-loglevel', 'error', '-y', '-i', input, '-af', 'loudnorm=I=-16:TP=-1.5:LRA=11', '-ar', '44100', '-b:a', '192k', output]);
  if (r.status !== 0) throw new Error(`ffmpeg mp3 dönüştürme başarısız: ${r.stderr}`);
};

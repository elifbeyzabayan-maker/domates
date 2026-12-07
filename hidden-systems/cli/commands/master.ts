import {execFileSync, spawnSync} from 'node:child_process';
import {existsSync, mkdirSync} from 'node:fs';
import {join} from 'node:path';
import {FPS, buildShortTimeline, buildTimeline} from '../../src/lib/timing';
import {CliError, Issues, log} from '../lib/log';
import {freshAudioManifest, loadProject} from '../lib/project';
import {
  DEFAULT_MUSIC_LEVEL_DB,
  SFX_LEVEL_DB,
  musicSource,
  parseIntegratedLufs,
  planSfx,
  sfxSource,
  type SfxEvent,
} from '../lib/sound';

/**
 * master <slug>: render edilmiş videolara müzik + efekt ekler, müziği konuşma sırasında kısar
 * (sidechain) ve sesi YouTube'un hedefi −14 LUFS / −1,5 dBTP'ye getirir (iki geçişli loudnorm).
 * Görüntü yeniden kodlanmaz (kopyalanır). Çıktı: main-master.mp4, shorts/<id>-master.mp4.
 */
export const TARGET_LUFS = -14;

const ffmpeg = (args: string[]) => execFileSync('ffmpeg', ['-hide_banner', '-nostats', ...args], {encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'], maxBuffer: 64 * 1024 * 1024});
const stderrOf = (args: string[]): string => {
  const r = spawnSync('ffmpeg', ['-hide_banner', '-nostats', ...args], {encoding: 'utf8', maxBuffer: 64 * 1024 * 1024});
  return String(r.stderr ?? '');
};

const lufsOf = (input: string[], filterPrefix = ''): number => {
  const log = stderrOf([...input, '-af', `${filterPrefix}ebur128`, '-f', 'null', '-']);
  const v = parseIntegratedLufs(log);
  if (v === null || !Number.isFinite(v)) throw new CliError(`Ses yüksekliği ölçülemedi: ${input.join(' ')}`);
  return v;
};

type Job = {input: string; output: string; events: SfxEvent[]; duration: number; mutes?: [number, number][]};

type MusicFile = {path: string; start: number} | undefined;

/** Anlatım sesine hafif "doğal" işleme (bkz. docs/ses-dogallik.md) */
export const VOICE_FX_NATURAL =
  'highpass=f=70,equalizer=f=220:t=q:w=1:g=1.5,equalizer=f=3200:t=q:w=1.2:g=-1.5,deesser=i=0.4:m=0.5:f=0.5,' +
  'acompressor=threshold=-20dB:ratio=3:attack=8:release=160:makeup=2,aecho=0.9:0.45:22|41:0.10|0.06';

const masterOne = (job: Job, music: 'documentary' | 'curious' | 'none', musicLevelDb: number, sfxOn: boolean, tmp: string, file?: MusicFile, voiceFx?: string) => {
  const voiceLufs = lufsOf(['-i', job.input]);
  const inputs: string[] = ['-i', job.input];
  const chains: string[] = [`[0:a]aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo,${voiceFx ? voiceFx + ',' : ''}asplit=2[voice][sc]`];
  const mixLabels = ['[voice]'];
  let idx = 1;

  if (music !== 'none') {
    const musicFile = file
      ? join(tmp, `music-file-${file.start}-${Math.ceil(job.duration)}-${file.path.replace(/[^a-z0-9]+/gi, '_')}.wav`)
      : join(tmp, `music-${music}-${Math.ceil(job.duration)}.wav`);
    if (!existsSync(musicFile)) {
      if (file) ffmpeg(['-y', '-ss', String(file.start), '-t', String(job.duration + 1), '-i', file.path, '-ac', '2', '-ar', '44100', musicFile]);
      else ffmpeg(['-y', '-f', 'lavfi', '-i', musicSource(music, job.duration + 1), musicFile]);
    }
    const musicLufs = lufsOf(['-i', musicFile]);
    const gain = voiceLufs + musicLevelDb - musicLufs;
    inputs.push('-i', musicFile);
    chains.push(
      `[${idx}:a]volume=${gain.toFixed(2)}dB,${(job.mutes ?? []).map(([a, b]) => `volume=0:enable='between(t,${a.toFixed(2)},${b.toFixed(2)})',`).join('')}afade=t=in:d=2,afade=t=out:st=${Math.max(0, job.duration - 3).toFixed(2)}:d=3[mraw]`,
      `[mraw][sc]sidechaincompress=threshold=0.02:ratio=6:attack=40:release=700:makeup=1[music]`,
    );
    mixLabels.push('[music]');
    idx++;
  } else {
    chains.push('[sc]anullsink');
  }

  if (sfxOn) {
    const cache = new Map<string, {file: string; lufs: number}>();
    for (const ev of job.events) {
      const key = `${ev.type}-${ev.duration.toFixed(1)}`;
      if (!cache.has(key)) {
        const file = join(tmp, `sfx-${key}.wav`);
        if (!existsSync(file)) ffmpeg(['-y', '-f', 'lavfi', '-i', sfxSource(ev.type, ev.duration), file]);
        cache.set(key, {file, lufs: lufsOf(['-i', file])});
      }
      const {file, lufs} = cache.get(key)!;
      const gain = voiceLufs + SFX_LEVEL_DB[ev.type] - lufs;
      const delay = Math.round(ev.start * 1000);
      inputs.push('-i', file);
      chains.push(`[${idx}:a]volume=${gain.toFixed(2)}dB,adelay=${delay}|${delay}[s${idx}]`);
      mixLabels.push(`[s${idx}]`);
      idx++;
    }
  }

  const mix = `${mixLabels.join('')}amix=inputs=${mixLabels.length}:normalize=0:duration=first[mix]`;
  const base = [...chains, mix].join(';');

  // 1. geçiş: ölçüm
  const measureLog = stderrOf([...inputs, '-filter_complex', `${base};[mix]loudnorm=I=${TARGET_LUFS}:TP=-1.5:LRA=11:print_format=json[o]`, '-map', '[o]', '-f', 'null', '-']);
  const json = measureLog.slice(measureLog.lastIndexOf('{'), measureLog.lastIndexOf('}') + 1);
  let m: {input_i: string; input_tp: string; input_lra: string; input_thresh: string; target_offset: string};
  try {
    m = JSON.parse(json);
  } catch {
    throw new CliError(`loudnorm ölçümü okunamadı (${job.input})`);
  }
  // 2. geçiş: doğrusal normalleştirme
  const ln = `loudnorm=I=${TARGET_LUFS}:TP=-1.5:LRA=11:measured_I=${m.input_i}:measured_TP=${m.input_tp}:measured_LRA=${m.input_lra}:measured_thresh=${m.input_thresh}:offset=${m.target_offset}:linear=true`;
  ffmpeg([
    '-y', ...inputs,
    '-filter_complex', `${base};[mix]${ln},aresample=48000[o]`,
    '-map', '0:v', '-c:v', 'copy', '-map', '[o]', '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart',
    job.output,
  ]);
  const finalLufs = lufsOf(['-i', job.output]);
  const ok = Math.abs(finalLufs - TARGET_LUFS) <= 1;
  log[ok ? 'ok' : 'warn'](
    `${job.output.split('/').slice(-2).join('/')}: ${finalLufs.toFixed(1)} LUFS (hedef ${TARGET_LUFS}) · müzik: ${file ? 'dosya' : music} · efekt: ${sfxOn ? job.events.length : 0}`,
  );
  return ok;
};

export const master = (slug: string, opts: {only?: string}) => {
  const issues = new Issues();
  const p = loadProject(slug, issues);
  if (!p.scenario) {
    issues.print('Senaryo');
    throw new CliError('Senaryo yüklenemedi');
  }
  const scenario = p.scenario;
  const audio = freshAudioManifest(p);
  const sound = scenario.sound ?? {music: 'documentary' as const, sfx: true};
  const musicLevel = sound.musicLevelDb ?? DEFAULT_MUSIC_LEVEL_DB;
  const tmp = join(p.paths.out, 'sound-cache');
  mkdirSync(tmp, {recursive: true});

  const jobs: Job[] = [];
  if (!opts.only || opts.only === 'main') {
    if (!existsSync(p.paths.mainVideo)) log.warn(`Ana video yok, atlandı: ${p.paths.mainVideo}`);
    else {
      const tl = buildTimeline(scenario, audio);
      const end = tl.reduce((s, t) => s + t.durationInFrames, 0) / FPS;
      const muted = new Set(sound.muteMusicScenes ?? []);
      const mutes = tl
        .filter((t) => muted.has(t.scene.id))
        .map((t): [number, number] => [t.from / FPS, (t.from + t.durationInFrames) / FPS]);
      jobs.push({input: p.paths.mainVideo, output: join(p.paths.out, 'main-master.mp4'), events: planSfx(tl, FPS), duration: end, mutes});
    }
  }
  for (const short of scenario.shorts) {
    if (opts.only && opts.only !== short.id && opts.only !== 'shorts') continue;
    const file = join(p.paths.shortsDir, `${short.id}.mp4`);
    if (!existsSync(file)) continue;
    const tl = buildShortTimeline(scenario, audio, short);
    const end = tl.reduce((s, t) => s + t.durationInFrames, 0) / FPS;
    jobs.push({input: file, output: join(p.paths.shortsDir, `${short.id}-master.mp4`), events: planSfx(tl, FPS), duration: end});
  }
  if (!jobs.length) throw new CliError(`Master yapılacak video yok: önce render/shorts çalıştırın`);
  const file: MusicFile =
    sound.musicFile && sound.music !== 'none' ? {path: join(p.paths.dir, sound.musicFile), start: sound.musicStartSeconds ?? 0} : undefined;
  if (file && !existsSync(file.path)) throw new CliError(`Müzik dosyası yok: ${file.path}`);
  log.step(
    `Master: ${jobs.length} video · müzik ${file ? sound.musicFile : sound.music} (${musicLevel} dB) · efektler ${sound.sfx ? 'açık' : 'kapalı'}`,
  );
  let ok = true;
  const fx = sound.voiceFx === 'natural' ? VOICE_FX_NATURAL : undefined;
  for (const j of jobs) ok = masterOne(j, sound.music, musicLevel, sound.sfx, tmp, file, fx) && ok;
  return ok;
};

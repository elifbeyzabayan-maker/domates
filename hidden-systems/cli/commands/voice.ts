import {existsSync, mkdirSync, writeFileSync} from 'node:fs';
import {join} from 'node:path';
import {synthesizeElevenLabs} from '../lib/elevenlabs';
import {synthesizeEspeak} from '../lib/espeak';
import {synthesize} from '../lib/fish-audio';
import {CliError, Issues, log} from '../lib/log';
import {audioDuration} from '../lib/media';
import {loadProject} from '../lib/project';
import {writeJson} from '../lib/paths';
import {providerLabel, voiceHash, voiceSettings} from '../lib/voice-hash';

/**
 * voice <slug> — her anlatımlı sahne için seçili sağlayıcıyla (Fish Audio / eSpeak NG) ses üretir.
 * Metin + ses ayarları değişmediyse (hash aynıysa) istek atılmaz.
 */
export const voice = async (slug: string, opts: {force?: boolean; dryRun?: boolean; scene?: string}) => {
  const issues = new Issues();
  const p = loadProject(slug, issues);
  if (!p.scenario) {
    issues.print('Senaryo');
    return false;
  }
  let settings;
  try {
    settings = voiceSettings(p.scenario, {allowMissingVoiceId: opts.dryRun});
  } catch (e) {
    throw new CliError((e as Error).message);
  }
  log.info(`Sağlayıcı: ${providerLabel(settings.provider)} · ses: ${settings.voiceId || '(tanımsız)'} · ${settings.model}`);

  const scenes = p.scenario.scenes.filter((s) => s.narration && (!opts.scene || s.id === opts.scene));
  if (opts.scene && scenes.length === 0) throw new CliError(`Anlatımlı sahne bulunamadı: ${opts.scene}`);
  for (const s of scenes) {
    if (/\bTODO\b/.test(s.narration!)) throw new CliError(`Sahne ${s.id} hâlâ TODO içeriyor — ses üretilmedi`);
  }

  mkdirSync(p.paths.audioDir, {recursive: true});
  let generated = 0;
  let skipped = 0;
  let chars = 0;

  const narrated = p.scenario.scenes.filter((s) => s.narration);
  let creditsUsed = 0;
  for (const scene of scenes) {
    const text = scene.narration!;
    const hash = voiceHash(text, settings);
    const file = `audio/${scene.id}.mp3`;
    const abs = join(p.paths.dir, file);
    const entry = p.audio.scenes[scene.id];
    if (!opts.force && entry?.hash === hash && existsSync(join(p.paths.dir, entry.file))) {
      skipped++;
      log.info(`  ${scene.id}: önbellekte, atlandı`);
      continue;
    }
    chars += text.length;
    if (opts.dryRun) {
      log.info(`  ${scene.id}: üretilecek (${text.length} karakter)`);
      continue;
    }
    log.info(`  ${scene.id}: üretiliyor (${text.length} karakter)…`);
    let audio: Buffer;
    let words: {w: string; s: number; e: number}[] | undefined;
    if (settings.provider === 'espeak') {
      audio = synthesizeEspeak(text, settings.voiceId, settings.speed);
    } else if (settings.provider === 'elevenlabs') {
      const i = narrated.findIndex((s) => s.id === scene.id);
      const r = await synthesizeElevenLabs({
        text,
        voiceId: settings.voiceId,
        model: settings.model,
        languageCode: p.scenario.language,
        speed: settings.speed,
        stability: settings.stability,
        previousText: narrated[i - 1]?.narration,
        nextText: narrated[i + 1]?.narration,
      });
      audio = r.audio;
      words = r.words;
      creditsUsed += r.characterCost ?? text.length;
    } else {
      audio = await synthesize({text, referenceId: settings.voiceId, speed: settings.speed});
    }
    writeFileSync(abs, audio);
    p.audio.scenes[scene.id] = {
      file,
      hash,
      durationInSeconds: Number(audioDuration(abs).toFixed(3)),
      createdAt: new Date().toISOString(),
      ...(words?.length ? {words} : {}),
    };
    // Her sahneden sonra yaz: yarıda kesilirse üretilenler kaybolmaz
    writeJson(p.paths.audioManifest, p.audio);
    generated++;
  }

  log.step('Ses özeti');
  if (opts.dryRun) log.info(`  Kuru çalıştırma: ${scenes.length - skipped} sahne, ${chars} karakter üretilecekti`);
  else log.ok(`${generated} sahne üretildi, ${skipped} sahne önbellekten (${chars} karakter${creditsUsed ? `, ~${creditsUsed} kredi` : ''})`);
  return true;
};

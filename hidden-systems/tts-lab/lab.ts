#!/usr/bin/env node
/**
 * TTS Lab — sağlayıcı/ses karşılaştırması. Üretim hattından bağımsızdır.
 *
 *   npm run tts-lab -- voices  [--provider elevenlabs]            Türkçe erkek sesleri listeler (ücretsiz)
 *   npm run tts-lab -- run --voices <id,id,...> [--text dosya] [--speed 1] [--max-chars 3000] [--confirm]
 *
 * `run` varsayılan olarak KURU çalışır (maliyet tahmini). Gerçek API çağrısı için --confirm gerekir.
 */
import {copyFileSync, existsSync, mkdirSync, readFileSync, writeFileSync} from 'node:fs';
import {dirname, join, resolve} from 'node:path';
import {fileURLToPath} from 'node:url';
import {parseArgs} from 'node:util';
import {loadEnv} from '../cli/lib/env';
import {probe} from '../cli/lib/media';
import {spawnSync} from 'node:child_process';
import {elevenlabs} from './providers/elevenlabs';
import type {TtsProvider} from './providers/types';
import {renderBlindPage} from './report';

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, '..');
const PROVIDERS: Record<string, TtsProvider> = {elevenlabs};

const getProvider = (id: string) => {
  const p = PROVIDERS[id];
  if (!p) throw new Error(`Bilinmeyen sağlayıcı: ${id} (mevcut: ${Object.keys(PROVIDERS).join(', ')})`);
  return p;
};

const normalize = (input: string, output: string) => {
  const r = spawnSync('ffmpeg', ['-hide_banner', '-loglevel', 'error', '-y', '-i', input, '-af', 'loudnorm=I=-16:TP=-1.5:LRA=11', '-ar', '44100', '-b:a', '192k', output], {encoding: 'utf8'});
  if (r.status !== 0) throw new Error(`ffmpeg: ${r.stderr}`);
};

const wordCount = (t: string) => t.trim().split(/\s+/).filter(Boolean).length;

const main = async () => {
  loadEnv();
  const {positionals, values} = parseArgs({
    allowPositionals: true,
    options: {
      provider: {type: 'string', default: 'elevenlabs'},
      voices: {type: 'string'},
      text: {type: 'string', default: join(HERE, 'samples', 'belgesel-tr.txt')},
      speed: {type: 'string', default: '1'},
      'max-chars': {type: 'string', default: '3000'},
      confirm: {type: 'boolean', default: false},
      all: {type: 'boolean', default: false},
    },
  });
  const [command] = positionals;
  const provider = getProvider(values.provider!);

  if (command === 'voices') {
    const voices = await provider.listVoices();
    const filtered = values.all
      ? voices
      : voices.filter((v) => v.source === 'shared' || (v.gender ?? '').toLowerCase() === 'male');
    const outDir = join(ROOT, 'out', 'tts-lab');
    mkdirSync(outDir, {recursive: true});
    writeFileSync(join(outDir, `voices-${provider.id}.json`), JSON.stringify(voices, null, 2));
    for (const v of filtered) {
      console.log(
        `${v.source === 'own' ? 'kendi  ' : 'paylaşım'} ${v.id}  ${v.name}` +
          `${v.gender ? ` · ${v.gender}` : ''}${v.language ? ` · ${v.language}` : ''}${v.accent ? ` · ${v.accent}` : ''}` +
          `${v.description ? `\n          ${v.description.slice(0, 110)}` : ''}`,
      );
    }
    console.log(`\n${filtered.length} ses (tam liste: out/tts-lab/voices-${provider.id}.json)`);
    return;
  }

  if (command === 'run') {
    const voiceIds = (values.voices ?? '').split(',').map((s) => s.trim()).filter(Boolean);
    if (!voiceIds.length) throw new Error('--voices <id,id,...> gerekli (önce: npm run tts-lab -- voices)');
    if (!existsSync(values.text!)) throw new Error(`Metin dosyası yok: ${values.text}`);
    const text = readFileSync(values.text!, 'utf8').trim();
    const speed = Number(values.speed);
    const maxChars = Number(values['max-chars']);

    const per = provider.estimate(text);
    const totalChars = per.amount * voiceIds.length;
    const totalUsd = per.usd === null ? null : per.usd * voiceIds.length;
    console.log(`Sağlayıcı: ${provider.label} · model: ${provider.model}`);
    console.log(`Metin: ${[...text].length} karakter, ${wordCount(text)} kelime · ses sayısı: ${voiceIds.length}`);
    console.log(`Tahmini tüketim: ${totalChars} ${per.unit}${totalUsd === null ? '' : ` (~${totalUsd.toFixed(3)} $ API fiyatıyla)`}`);
    if (totalChars > maxChars) throw new Error(`Üst sınır aşılıyor: ${totalChars} > --max-chars ${maxChars}`);
    if (!values.confirm) {
      console.log('\nKuru çalıştırma — API çağrısı yapılmadı. Gerçek üretim için --confirm ekleyin.');
      return;
    }

    const stamp = new Date().toISOString().replace(/[:.]/g, '-').slice(0, 19);
    const dir = join(ROOT, 'out', 'tts-lab', stamp);
    mkdirSync(dir, {recursive: true});
    const results = [];
    for (const voiceId of voiceIds) {
      process.stdout.write(`  ${voiceId}: üretiliyor… `);
      const r = await provider.synthesize({text, voiceId, speed});
      const raw = join(dir, `${provider.id}-${voiceId}.raw.mp3`);
      const norm = join(dir, `${provider.id}-${voiceId}.mp3`);
      writeFileSync(raw, r.audio);
      normalize(raw, norm);
      const duration = probe(raw).durationInSeconds;
      const result = {
        provider: provider.id,
        model: provider.model,
        voiceId,
        file: `${provider.id}-${voiceId}.mp3`,
        durationSeconds: Number(duration.toFixed(2)),
        wordsPerMinute: Math.round(wordCount(text) / (duration / 60)),
        latencyMs: r.latencyMs,
        reportedCost: r.reportedCost,
        requestId: r.requestId,
      };
      results.push(result);
      console.log(`${result.durationSeconds} sn, ${result.wordsPerMinute} kel/dk, ${r.latencyMs} ms, maliyet: ${r.reportedCost ?? '?'}`);
    }
    copyFileSync(values.text!, join(dir, 'metin.txt'));
    writeFileSync(join(dir, 'report.json'), JSON.stringify({createdAt: new Date().toISOString(), text, speed, results}, null, 2));
    writeFileSync(join(dir, 'index.html'), renderBlindPage(text, results));
    console.log(`\nÇıktı: ${dir}\n  report.json · index.html (kör dinleme) · ses başına normalize edilmiş mp3`);
    return;
  }

  console.log(readFileSync(fileURLToPath(import.meta.url), 'utf8').split('*/')[0]);
};

main().catch((e: unknown) => {
  console.error(`✗ ${(e as Error).message}`);
  process.exitCode = 1;
});

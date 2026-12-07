#!/usr/bin/env node
/**
 * Hidden Systems CLI
 *   npm run hs -- <komut> [slug] [seçenekler]
 */
import {parseArgs} from 'node:util';
import {assetsAdd, assetsLibrary, assetsSearch} from './commands/assets';
import {assetsUpgrade} from './commands/upgrade';
import {master} from './commands/master';
import {qcOnly, renderMain, renderShorts} from './commands/render';
import {renderTest} from './commands/render-test';
import {research} from './commands/research';
import {script} from './commands/script';
import {status} from './commands/status';
import {studio} from './commands/studio';
import {visuals} from './commands/visuals';
import {voice} from './commands/voice';
import {loadEnv} from './lib/env';
import {CliError, log} from './lib/log';
import {assertSlug} from './lib/paths';

const HELP = `Hidden Systems — video üretim hattı

Kullanım: npm run hs -- <komut> <slug> [seçenekler]

Komutlar:
  research <slug> [--title "..."]   Proje iskeletini kurar / araştırmayı doğrular
  script   <slug> [--title "..."]   Taslak senaryo üretir / senaryoyu doğrular
  assets search <slug> --scene <id> [--source nasa|loc|archive|pexels|commons] [--kind image|video] [--query "..."]
                                    Sahne için aday görsel/video arar (lisansı uygun olanlar)
  assets add <slug> --scene <id> --source <src> --pick <no> [--depicts "..."] [--assign]
                                    Adayı indirir, lisansını manifeste yazar; --assign sahneye atar
  assets library                    Tüm projelerin görsel/telif tablosu (out/asset-library.csv)
  visuals  <slug>                   Sahne sahne görsel listesi (brif, atanmış görsel, lisans, arama)
  voice    <slug> [--force] [--dry-run] [--scene <id>] [--chapters]
                                    Fish Audio ile seslendirme (değişmeyenler atlanır)
  render   <slug> [--draft] [--force]
                                    1920x1080 ana videoyu render eder + kalite kontrol
  shorts   <slug> [--only <id>] [--draft] [--force]
                                    1080x1920 Shorts render eder + kalite kontrol
  master   <slug> [--only main|shorts|<short-id>]
                                    Müzik + efekt ekler, sesi −14 LUFS'a getirir (*-master.mp4)
  qc       <slug> [--draft]         Mevcut çıktılar için kalite kontrolü yeniden çalıştırır
  status   [slug]                   Projelerin aşama durumu
  studio   <slug>                   Remotion Studio'yu bu projeyle açar
  render-test                       10 saniyelik test kompozisyonu

Seçenekler:
  --draft    Sesi eksik sahnelerle (sessiz) render'a izin verir
  --force    Önbelleği yok sayar, yeniden üretir
`;

const main = async () => {
  loadEnv();
  const {positionals, values} = parseArgs({
    allowPositionals: true,
    options: {
      title: {type: 'string'},
      force: {type: 'boolean'},
      draft: {type: 'boolean'},
      'dry-run': {type: 'boolean'},
      chapters: {type: 'boolean'},
      scene: {type: 'string'},
      only: {type: 'string'},
      source: {type: 'string'},
      kind: {type: 'string'},
      query: {type: 'string'},
      limit: {type: 'string'},
      pick: {type: 'string'},
      depicts: {type: 'string'},
      assign: {type: 'boolean'},
      help: {type: 'boolean', short: 'h'},
    },
  });
  const [command, slugArg] = positionals;
  if (!command || values.help) {
    console.log(HELP);
    return true;
  }

  switch (command) {
    case 'research':
      return research(assertSlug(slugArg), {title: values.title});
    case 'script':
      return script(assertSlug(slugArg), {title: values.title});
    case 'assets': {
      const [, sub, slug] = positionals;
      if (sub === 'library') return assetsLibrary();
      if (sub === 'upgrade') return assetsUpgrade(assertSlug(slug));
      if (sub === 'search') return assetsSearch(assertSlug(slug), values);
      if (sub === 'add') return assetsAdd(assertSlug(slug), values);
      throw new CliError('Kullanım: assets search|add|upgrade <slug> … veya assets library');
    }
    case 'visuals':
      return visuals(assertSlug(slugArg));
    case 'voice':
      return voice(assertSlug(slugArg), {force: values.force, dryRun: values['dry-run'], scene: values.scene, chapters: values.chapters});
    case 'render':
      return renderMain(assertSlug(slugArg), {draft: values.draft, force: values.force});
    case 'shorts':
      return renderShorts(assertSlug(slugArg), {draft: values.draft, force: values.force, only: values.only});
    case 'master':
      return master(assertSlug(slugArg), {only: values.only});
    case 'qc':
      return qcOnly(assertSlug(slugArg), {draft: values.draft});
    case 'status':
      return status(slugArg ? assertSlug(slugArg) : undefined);
    case 'studio':
      return studio(assertSlug(slugArg));
    case 'render-test':
      return renderTest();
    default:
      throw new CliError(`Bilinmeyen komut: ${command}\n\n${HELP}`);
  }
};

main()
  .then((ok) => {
    process.exitCode = ok ? 0 : 1;
  })
  .catch((e: unknown) => {
    if (e instanceof CliError) log.error(e.message);
    else console.error(e);
    process.exitCode = 1;
  });

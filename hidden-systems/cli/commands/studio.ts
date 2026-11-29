import {spawn} from 'node:child_process';
import {join} from 'node:path';
import {env} from '../lib/env';
import {CliError} from '../lib/log';
import {projectExists} from '../lib/project';
import {ENTRY_POINT, ROOT, projectPaths} from '../lib/paths';

/** studio <slug> — Remotion Studio'yu bu projenin dosyalarıyla açar. */
export const studio = async (slug: string) => {
  if (!projectExists(slug)) throw new CliError(`Proje yok: ${slug}`);
  const args = ['studio', ENTRY_POINT, `--public-dir=${projectPaths(slug).dir}`];
  const browser = env('REMOTION_BROWSER_EXECUTABLE');
  if (browser) args.push(`--browser-executable=${browser}`);
  const child = spawn(join(ROOT, 'node_modules', '.bin', 'remotion'), args, {stdio: 'inherit', cwd: ROOT});
  await new Promise<void>((resolve) => child.on('exit', () => resolve()));
  return true;
};

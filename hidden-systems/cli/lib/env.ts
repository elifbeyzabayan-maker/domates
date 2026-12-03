import {existsSync} from 'node:fs';
import {join} from 'node:path';
import {ROOT} from './paths';

/** .env dosyasını (varsa) yükler. Node'un yerleşik özelliği; dotenv gerekmez. */
export const loadEnv = () => {
  const file = join(ROOT, '.env');
  if (existsSync(file)) process.loadEnvFile(file);
};

export const env = (name: string): string | undefined => {
  const v = process.env[name]?.trim();
  return v ? v : undefined;
};

export const fishConfig = () => ({
  apiKey: env('FISH_AUDIO_API_KEY'),
  defaultVoiceId: env('FISH_AUDIO_VOICE_ID'),
  model: env('FISH_AUDIO_MODEL') ?? 's1',
  baseUrl: (env('FISH_AUDIO_BASE_URL') ?? 'https://api.fish.audio').replace(/\/$/, ''),
});

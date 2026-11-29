import {fishConfig} from './env';
import {CliError} from './log';

/**
 * Fish Audio TTS istemcisi — REST API, Node'un yerleşik fetch'i ile (SDK yok).
 * Model ve adres .env üzerinden değiştirilebilir (FISH_AUDIO_MODEL, FISH_AUDIO_BASE_URL).
 *
 * Başka bir TTS servisine geçmek için bu dosyadaki `synthesize` imzasını koruyan
 * yeni bir modül yazmak yeterlidir.
 */
export type SynthesizeOptions = {
  text: string;
  referenceId: string;
  speed?: number;
};

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

export const synthesize = async ({text, referenceId, speed}: SynthesizeOptions): Promise<Buffer> => {
  const cfg = fishConfig();
  if (!cfg.apiKey) throw new CliError('FISH_AUDIO_API_KEY tanımlı değil (.env dosyasına ekleyin)');

  const body: Record<string, unknown> = {
    text,
    reference_id: referenceId,
    format: 'mp3',
    mp3_bitrate: 192,
    normalize: true,
    latency: 'normal',
  };
  if (speed && speed !== 1) body.prosody = {speed, volume: 0};

  let lastError = '';
  for (let attempt = 1; attempt <= 3; attempt++) {
    const res = await fetch(`${cfg.baseUrl}/v1/tts`, {
      method: 'POST',
      headers: {
        Authorization: `Bearer ${cfg.apiKey}`,
        'Content-Type': 'application/json',
        model: cfg.model,
      },
      body: JSON.stringify(body),
    });
    const type = res.headers.get('content-type') ?? '';
    if (res.ok && !type.includes('json')) {
      const buf = Buffer.from(await res.arrayBuffer());
      if (buf.length < 512) throw new CliError(`Fish Audio beklenmedik kısa yanıt döndürdü (${buf.length} bayt)`);
      return buf;
    }
    lastError = `HTTP ${res.status}: ${(await res.text()).slice(0, 500)}`;
    // Kimlik / istek hatalarında tekrar denemenin anlamı yok
    if (res.status < 500 && res.status !== 429) break;
    await sleep(1500 * attempt);
  }
  throw new CliError(`Fish Audio isteği başarısız — ${lastError}`);
};

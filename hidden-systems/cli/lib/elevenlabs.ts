import {CliError} from './log';

/**
 * ElevenLabs TTS — üretim hattı için (REST, fetch; SDK yok).
 * Anahtar: ELEVENLABS_API_KEY (xi-api-key başlığı). Model: ELEVENLABS_MODEL (varsayılan eleven_v4).
 * previous_text / next_text komşu sahnelerin metnini vererek sahneler arası tonlamanın doğal
 * akmasına yardım eder; bunlar önbellek özetine dahil edilmez (yalnızca sahnenin kendi metni).
 */
const BASE = 'https://api.elevenlabs.io';

export type ElevenRequest = {
  text: string;
  voiceId: string;
  model: string;
  languageCode?: string;
  speed?: number;
  /** 0 Creative · 0.5 Natural · 1 Robust (v3/v4) */
  stability?: number;
  previousText?: string;
  nextText?: string;
};

export const synthesizeElevenLabs = async (r: ElevenRequest): Promise<{audio: Buffer; characterCost: number | null}> => {
  const key = process.env.ELEVENLABS_API_KEY;
  if (!key) throw new CliError('ELEVENLABS_API_KEY tanımlı değil (.env)');
  const body: Record<string, unknown> = {text: r.text, model_id: r.model};
  if (r.languageCode) body.language_code = r.languageCode;
  if (r.previousText) body.previous_text = r.previousText;
  if (r.nextText) body.next_text = r.nextText;
  const vs: Record<string, number> = {};
  if (r.speed && r.speed !== 1) vs.speed = r.speed;
  if (r.stability !== undefined) vs.stability = r.stability;
  if (Object.keys(vs).length) body.voice_settings = vs;
  let last = '';
  for (let attempt = 1; attempt <= 3; attempt++) {
    const res = await fetch(`${BASE}/v1/text-to-speech/${encodeURIComponent(r.voiceId)}?output_format=mp3_44100_128`, {
      method: 'POST',
      headers: {'xi-api-key': key, 'Content-Type': 'application/json', Accept: 'audio/mpeg'},
      body: JSON.stringify(body),
    });
    if (res.ok) {
      const cost = res.headers.get('character-cost');
      return {audio: Buffer.from(await res.arrayBuffer()), characterCost: cost ? Number(cost) : null};
    }
    last = `HTTP ${res.status}: ${(await res.text()).slice(0, 400)}`;
    if (res.status < 500 && res.status !== 429) break;
    await new Promise((ok) => setTimeout(ok, 2000 * attempt));
  }
  throw new CliError(`ElevenLabs isteği başarısız — ${last}`);
};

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

type Alignment = {characters: string[]; character_start_times_seconds: number[]; character_end_times_seconds: number[]};

/** Karakter hizalamasından kelime zamanları (boşlukla ayrılmış parçalar; metindeki kelimelerle birebir). */
export const wordsFromAlignment = (a: Alignment): {w: string; s: number; e: number}[] => {
  const out: {w: string; s: number; e: number}[] = [];
  let cur = '';
  let s0 = 0;
  let last = 0;
  a.characters.forEach((c, i) => {
    if (/\s/.test(c)) {
      if (cur) out.push({w: cur, s: s0, e: last});
      cur = '';
    } else {
      if (!cur) s0 = a.character_start_times_seconds[i];
      cur += c;
      last = a.character_end_times_seconds[i];
    }
  });
  if (cur) out.push({w: cur, s: s0, e: last});
  return out;
};

export const synthesizeElevenLabs = async (
  r: ElevenRequest,
): Promise<{audio: Buffer; characterCost: number | null; words?: {w: string; s: number; e: number}[]}> => {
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
    // with-timestamps: ses + karakter hizalaması (kelime düzeyinde altyazı için)
    const res = await fetch(`${BASE}/v1/text-to-speech/${encodeURIComponent(r.voiceId)}/with-timestamps?output_format=mp3_44100_128`, {
      method: 'POST',
      headers: {'xi-api-key': key, 'Content-Type': 'application/json'},
      body: JSON.stringify(body),
    });
    if (res.ok) {
      const cost = res.headers.get('character-cost');
      const j = (await res.json()) as {audio_base64: string; alignment?: Alignment | null};
      return {
        audio: Buffer.from(j.audio_base64, 'base64'),
        characterCost: cost ? Number(cost) : null,
        words: j.alignment ? wordsFromAlignment(j.alignment) : undefined,
      };
    }
    last = `HTTP ${res.status}: ${(await res.text()).slice(0, 400)}`;
    if (res.status < 500 && res.status !== 429) break;
    await new Promise((ok) => setTimeout(ok, 2000 * attempt));
  }
  throw new CliError(`ElevenLabs isteği başarısız — ${last}`);
};

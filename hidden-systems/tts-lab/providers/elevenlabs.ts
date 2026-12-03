import type {LabVoice, SynthesisRequest, SynthesisResult, TtsProvider} from './types';

/**
 * ElevenLabs — REST API, Node'un yerleşik fetch'i (SDK yok).
 * Anahtar: ELEVENLABS_API_KEY (xi-api-key başlığı).
 * Gerekli anahtar izinleri: Text to Speech, Voices (Read); isteğe bağlı Models/User (Read).
 */
const BASE = 'https://api.elevenlabs.io';
export const ELEVENLABS_MODEL = process.env.ELEVENLABS_MODEL ?? 'eleven_v4';
/** API fiyatı (kaynak: ikincil kaynaklar, 2026-11): 1.000 karakter başına 0,08 $ */
const USD_PER_1K_CHARS = 0.08;

const key = () => {
  const k = process.env.ELEVENLABS_API_KEY;
  if (!k) throw new Error('ELEVENLABS_API_KEY tanımlı değil (.env)');
  return k;
};

const api = async (path: string, init: RequestInit = {}) => {
  const res = await fetch(`${BASE}${path}`, {...init, headers: {'xi-api-key': key(), ...(init.headers ?? {})}});
  if (!res.ok) {
    const body = await res.text();
    throw new Error(`ElevenLabs ${init.method ?? 'GET'} ${path} → HTTP ${res.status}: ${body.slice(0, 400)}`);
  }
  return res;
};

type OwnVoice = {voice_id: string; name: string; category?: string; labels?: Record<string, string>; preview_url?: string; description?: string};
type SharedVoice = {voice_id: string; name: string; gender?: string; language?: string; accent?: string; description?: string; preview_url?: string; use_case?: string};

export const elevenlabs: TtsProvider = {
  id: 'elevenlabs',
  label: 'ElevenLabs',
  model: ELEVENLABS_MODEL,

  estimate: (text) => {
    const chars = [...text].length;
    return {unit: 'karakter', amount: chars, usd: (chars / 1000) * USD_PER_1K_CHARS};
  },

  /** Kendi kütüphanendeki sesler + paylaşılan kütüphanedeki Türkçe erkek sesler (ücretsiz çağrılar). */
  listVoices: async () => {
    const own = (await (await api('/v2/voices?page_size=100')).json()) as {voices: OwnVoice[]};
    const shared = (await (await api('/v1/shared-voices?page_size=50&language=tr&gender=male')).json()) as {
      voices: SharedVoice[];
    };
    const out: LabVoice[] = [
      ...own.voices.map((v) => ({
        provider: 'elevenlabs',
        id: v.voice_id,
        name: v.name,
        gender: v.labels?.gender,
        language: v.labels?.language,
        accent: v.labels?.accent,
        description: v.description ?? v.labels?.description,
        previewUrl: v.preview_url,
        source: 'own' as const,
      })),
      ...shared.voices.map((v) => ({
        provider: 'elevenlabs',
        id: v.voice_id,
        name: v.name,
        gender: v.gender,
        language: v.language,
        accent: v.accent,
        description: [v.use_case, v.description].filter(Boolean).join(' — '),
        previewUrl: v.preview_url,
        source: 'shared' as const,
      })),
    ];
    return out;
  },

  synthesize: async ({text, voiceId, speed}: SynthesisRequest): Promise<SynthesisResult> => {
    const body: Record<string, unknown> = {text, model_id: ELEVENLABS_MODEL, language_code: 'tr'};
    if (speed && speed !== 1) body.voice_settings = {speed};
    const t0 = performance.now();
    const res = await api(`/v1/text-to-speech/${encodeURIComponent(voiceId)}?output_format=mp3_44100_128`, {
      method: 'POST',
      headers: {'Content-Type': 'application/json', Accept: 'audio/mpeg'},
      body: JSON.stringify(body),
    });
    const audio = Buffer.from(await res.arrayBuffer());
    const cost = res.headers.get('character-cost') ?? res.headers.get('x-character-count');
    return {
      audio,
      reportedCost: cost ? Number(cost) : null,
      requestId: res.headers.get('request-id'),
      latencyMs: Math.round(performance.now() - t0),
    };
  },
};

import type {Scenario} from '../../src/schema/scenario';
import {fishConfig} from './env';
import {DEFAULT_ESPEAK_VOICE, espeakVersion} from './espeak';
import {sha256} from './hash';
import {DEFAULT_KOKORO_VOICE, KOKORO_MODEL} from './kokoro';

/** Sesi belirleyen ayarlar. Bunlardan biri değişirse ses yeniden üretilir. */
export type VoiceSettings = {
  provider: 'fish-audio' | 'espeak' | 'elevenlabs' | 'kokoro';
  /** Fish: referenceId, eSpeak: ses adı */
  voiceId: string;
  /** Fish: model adı, eSpeak: program sürümü */
  model: string;
  speed: number;
  /** Yalnızca ElevenLabs; tanımsızsa önbellek özetine girmez (eski sesler geçerli kalır). */
  stability?: number;
};

export const voiceSettings = (scenario: Scenario, opts: {allowMissingVoiceId?: boolean} = {}): VoiceSettings => {
  const v = scenario.voice ?? {provider: 'fish-audio' as const};
  const speed = v.speed ?? 1;
  if (v.provider === 'elevenlabs') {
    const voiceId = v.voiceId ?? process.env.ELEVENLABS_VOICE_ID?.trim() ?? '';
    if (!voiceId && !opts.allowMissingVoiceId) {
      throw new Error('ElevenLabs ses kimliği yok: scenario.json voice.voiceId veya ELEVENLABS_VOICE_ID tanımlayın');
    }
    return {provider: 'elevenlabs', voiceId, model: process.env.ELEVENLABS_MODEL?.trim() || 'eleven_v4', speed, ...(v.stability !== undefined ? {stability: v.stability} : {})};
  }
  if (v.provider === 'kokoro') {
    return {provider: 'kokoro', voiceId: v.kokoroVoice ?? DEFAULT_KOKORO_VOICE, model: `${KOKORO_MODEL}:${JSON.stringify(v.humanize ?? {})}`, speed};
  }
  if (v.provider === 'espeak') {
    return {provider: 'espeak', voiceId: v.espeakVoice ?? DEFAULT_ESPEAK_VOICE, model: `espeak-ng-${safeEspeakVersion()}`, speed};
  }
  const cfg = fishConfig();
  const voiceId = v.referenceId ?? cfg.defaultVoiceId ?? '';
  if (!voiceId && !opts.allowMissingVoiceId) {
    throw new Error('Ses kimliği yok: scenario.json voice.referenceId veya FISH_AUDIO_VOICE_ID tanımlayın');
  }
  return {provider: 'fish-audio', voiceId, model: cfg.model, speed};
};

const safeEspeakVersion = () => {
  try {
    return espeakVersion();
  } catch {
    return 'missing';
  }
};

export const voiceHash = (text: string, s: VoiceSettings) =>
  sha256(JSON.stringify({v: 2, text: text.trim(), ...s, format: 'mp3'}));

export const providerLabel = (p: VoiceSettings['provider']) =>
  p === 'espeak' ? 'eSpeak NG (sentetik ses)' : p === 'kokoro' ? 'Kokoro (yerel, açık kaynak)' : p === 'elevenlabs' ? 'ElevenLabs' : 'Fish Audio';

import {sha256} from './hash';

export type VoiceParams = {text: string; referenceId: string; model: string; speed?: number};

/** Bir sahnenin sesini benzersiz tanımlayan özet. Bunlardan biri değişirse ses yeniden üretilir. */
export const voiceHash = (p: VoiceParams) =>
  sha256(JSON.stringify({v: 1, text: p.text.trim(), referenceId: p.referenceId, model: p.model, speed: p.speed ?? 1, format: 'mp3'}));

/**
 * TTS karşılaştırma modülü için ortak sağlayıcı arayüzü.
 * Bu modül üretim hattından (cli/commands/voice.ts) bağımsızdır.
 */
export type LabVoice = {
  provider: string;
  id: string;
  name: string;
  gender?: string;
  language?: string;
  accent?: string;
  description?: string;
  previewUrl?: string;
  /** Kendi kütüphanende mi (doğrudan kullanılabilir) yoksa paylaşılan kütüphanede mi */
  source: 'own' | 'shared';
};

export type SynthesisRequest = {
  text: string;
  voiceId: string;
  speed?: number;
};

export type SynthesisResult = {
  audio: Buffer;
  /** Sağlayıcının bildirdiği maliyet (ör. ElevenLabs kredisi); bilinmiyorsa null */
  reportedCost: number | null;
  requestId: string | null;
  latencyMs: number;
};

export interface TtsProvider {
  id: string;
  label: string;
  model: string;
  /** Çalıştırmadan önce tahmini maliyet (birim + miktar) */
  estimate(text: string): {unit: string; amount: number; usd: number | null};
  listVoices(): Promise<LabVoice[]>;
  synthesize(req: SynthesisRequest): Promise<SynthesisResult>;
}

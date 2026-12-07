/**
 * Altyazı üretimi. Remotion (ekrandaki altyazı) ve CLI (.srt + kalite kontrol)
 * aynı fonksiyonu kullanır; böylece ekrandaki metin ile .srt birebir aynıdır.
 *
 * Kelime zamanları (ElevenLabs hizalaması) varsa her parça gerçek kelime zamanlarına oturur;
 * yoksa konuşma süresine karakter sayısıyla orantılı dağıtılır.
 */
import type {WordTiming} from '../schema/audio';

/** words: o parçadaki kelimelerin zamanları (varsa; ekranda o an söylenen kelime vurgulanır) */
export type Cue = {text: string; start: number; end: number; words?: WordTiming[]};

export const MAIN_CAPTION_CHARS = 64;
export const SHORT_CAPTION_CHARS = 24;

const greedy = (words: string[], limit: number): string[] => {
  const out: string[] = [];
  let line = '';
  for (const w of words) {
    const next = line ? line + ' ' + w : w;
    if (line && next.length > limit) {
      out.push(line);
      line = w;
    } else {
      line = next;
    }
  }
  if (line) out.push(line);
  return out;
};

/** Uzun cümleyi maxChars'ı aşmayan, uzunlukları dengeli parçalara böler. */
const splitLong = (sentence: string, maxChars: number): string[] => {
  const words = sentence.split(/\s+/).filter(Boolean);
  const fallback = greedy(words, maxChars);
  // En az parça sayısından başla; o sayıda parçaya dengeli sığan ilk bölmeyi seç.
  for (let n = Math.ceil(sentence.length / maxChars); n <= fallback.length; n++) {
    const limit = Math.min(maxChars, Math.ceil((sentence.length / n) * 1.15));
    const parts = greedy(words, limit);
    if (parts.length <= n) return parts;
  }
  return fallback;
};

export const splitCaptionText = (text: string, maxChars: number): string[] => {
  const sentences = text
    .replace(/\s+/g, ' ')
    .trim()
    .split(/(?<=[.!?…])\s+/)
    .filter(Boolean);
  return sentences.flatMap((s) => (s.length <= maxChars ? [s] : splitLong(s, maxChars)));
};

/** Sahne başına göre (saniye) altyazı parçaları */
export const captionCues = (text: string, speechSeconds: number, maxChars: number, words?: WordTiming[]): Cue[] => {
  const parts = splitCaptionText(text, maxChars);
  // Kelime zamanları metindeki kelimelerle aynı sayıdaysa onları kullan
  const tokens = parts.reduce((n, p) => n + p.split(/\s+/).filter(Boolean).length, 0);
  if (words && words.length === tokens) {
    let k = 0;
    return parts.map((p, i) => {
      const n = p.split(/\s+/).filter(Boolean).length;
      const first = words[k];
      const last = words[k + n - 1];
      k += n;
      const next = words[k];
      // bir sonraki parçaya kadar ekranda kalsın (boşluk kısa ise)
      const end = next && next.s - last.e < 0.6 ? next.s : last.e + 0.25;
      return {
        text: p,
        start: i === 0 ? Math.min(first.s, 0.05) : first.s,
        end: Math.min(end, Math.max(speechSeconds, last.e + 0.25)),
        words: words.slice(k - n, k),
      };
    });
  }
  const total = parts.reduce((s, p) => s + p.length, 0) || 1;
  let t = 0;
  return parts.map((p) => {
    const d = (p.length / total) * speechSeconds;
    const cue = {text: p, start: t, end: t + d};
    t += d;
    return cue;
  });
};

const srtTime = (s: number) => {
  const ms = Math.max(0, Math.round(s * 1000));
  const h = Math.floor(ms / 3_600_000);
  const m = Math.floor((ms % 3_600_000) / 60_000);
  const sec = Math.floor((ms % 60_000) / 1000);
  const pad = (n: number, l = 2) => String(n).padStart(l, '0');
  return `${pad(h)}:${pad(m)}:${pad(sec)},${pad(ms % 1000, 3)}`;
};

export const toSrt = (cues: Cue[]) =>
  cues.map((c, i) => `${i + 1}\n${srtTime(c.start)} --> ${srtTime(c.end)}\n${c.text}\n`).join('\n');

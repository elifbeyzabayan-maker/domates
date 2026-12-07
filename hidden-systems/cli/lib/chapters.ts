/**
 * Bölüm modu (`voice --chapters`): ardışık sahneler tek istekte seslendirilir (tonlama sahneler arasında kopmaz),
 * ses kelime zamanlarından sahnelere bölünür. Saf yardımcılar burada (test edilebilir).
 */
export type Word = {w: string; s: number; e: number};

/** Sahneleri en fazla maxChars karakterlik ardışık gruplara ayırır (sahne bölünmez). */
export const groupScenes = <T extends {narration: string}>(scenes: T[], maxChars: number): T[][] => {
  const groups: T[][] = [];
  let cur: T[] = [];
  let n = 0;
  for (const s of scenes) {
    if (cur.length && n + s.narration.length > maxChars) {
      groups.push(cur);
      cur = [];
      n = 0;
    }
    cur.push(s);
    n += s.narration.length + 2;
  }
  if (cur.length) groups.push(cur);
  return groups;
};

const tokenCount = (t: string) => t.split(/\s+/).filter(Boolean).length;

/**
 * Grup sesinin kelime zamanlarını sahnelere böler. Kesim noktası: bir sonraki sahnenin ilk kelimesinden `lead` sn önce.
 * Dönüş: her sahne için [başlangıç, bitiş) ve sahneye göre kaydırılmış kelimeler. Kelime sayısı tutmazsa null.
 */
export const splitByScenes = (
  narrations: string[],
  words: Word[],
  totalSeconds: number,
  lead = 0.08,
): {start: number; end: number; words: Word[]}[] | null => {
  const counts = narrations.map(tokenCount);
  if (counts.reduce((a, b) => a + b, 0) !== words.length) return null;
  const out: {start: number; end: number; words: Word[]}[] = [];
  let k = 0;
  for (let i = 0; i < counts.length; i++) {
    const ws = words.slice(k, k + counts[i]);
    k += counts[i];
    const start = i === 0 ? 0 : Math.max(0, ws[0].s - lead);
    const nextFirst = words[k];
    const end = nextFirst ? Math.max(start + 0.1, nextFirst.s - lead) : totalSeconds;
    out.push({start, end, words: ws.map((w) => ({w: w.w, s: +(w.s - start).toFixed(3), e: +(w.e - start).toFixed(3)}))});
  }
  return out;
};

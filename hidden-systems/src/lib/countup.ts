/**
 * Rakam kartında sayarak artan değer: "$787,637", "2.5M", "~3,000", "+69%", "4–5%" gibi değerlerin
 * sayı kısmını ayırır. Yıllar ("1928"), tarihler ("APR 27") ve harfle başlayan değerler sayılmaz.
 */
export type Countable = {prefix: string; target: number; decimals: number; commas: boolean; suffix: string};

export const parseCountable = (value: string): Countable | null => {
  const m = value.match(/^([~+$€£−-]{0,2})(\d[\d,]*(?:\.\d+)?)(.*)$/);
  if (!m) return null;
  const [, prefix, num, suffix] = m;
  const plain = num.replace(/,/g, '');
  const target = Number(plain);
  if (!Number.isFinite(target) || target === 0) return null;
  // Yıl gibi görünen yalın 4 haneli sayılar sayılmaz.
  if (!prefix && !suffix && /^\d{4}$/.test(plain) && target >= 1000 && target <= 2100) return null;
  const decimals = plain.includes('.') ? plain.split('.')[1].length : 0;
  return {prefix, target, decimals, commas: num.includes(','), suffix};
};

export const formatCountable = (c: Countable, progress: number): string => {
  const v = c.target * Math.min(1, Math.max(0, progress));
  const n = c.decimals ? v.toFixed(c.decimals) : String(Math.round(v));
  const withCommas = c.commas ? n.replace(/\B(?=(\d{3})+(?!\d))/g, ',') : n;
  return `${c.prefix}${withCommas}${c.suffix}`;
};

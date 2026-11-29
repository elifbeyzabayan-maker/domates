/** Hidden Systems görsel kimliği — koyu, sade, belgesel tonu. */
export const colors = {
  background: '#0a0c0f',
  surface: '#14181e',
  text: '#ece8df',
  muted: '#9aa0a6',
  accent: '#c9a24b',
  captionBg: 'rgba(8, 10, 13, 0.72)',
} as const;

export const fonts = {
  sans: "Inter, 'Helvetica Neue', Arial, 'Liberation Sans', sans-serif",
  serif: "'Playfair Display', Georgia, 'Times New Roman', 'Liberation Serif', serif",
} as const;

export const BRAND = 'HIDDEN SYSTEMS';

/** Sahne geçişlerinde kullanılan kararma süresi (kare). */
export const FADE_FRAMES = 12;

/** Boyutları kısa kenara göre ölçekler: 1080 px kısa kenar = 1. */
export const unitFor = (width: number, height: number) => Math.min(width, height) / 1080;

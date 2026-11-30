import {continueRender, delayRender} from 'remotion';
// Yazı tipleri projeyle birlikte gelir (OFL-1.1, @fontsource); render hangi
// makinede yapılırsa yapılsın aynı görünür. Türkçe karakterler (ğ, ş, İ, ı) latin-ext'te.
import interLatin400 from '@fontsource/inter/files/inter-latin-400-normal.woff2';
import interLatinExt400 from '@fontsource/inter/files/inter-latin-ext-400-normal.woff2';
import interLatin600 from '@fontsource/inter/files/inter-latin-600-normal.woff2';
import interLatinExt600 from '@fontsource/inter/files/inter-latin-ext-600-normal.woff2';
import interLatin800 from '@fontsource/inter/files/inter-latin-800-normal.woff2';
import interLatinExt800 from '@fontsource/inter/files/inter-latin-ext-800-normal.woff2';
import pfLatin400 from '@fontsource/playfair-display/files/playfair-display-latin-400-normal.woff2';
import pfLatinExt400 from '@fontsource/playfair-display/files/playfair-display-latin-ext-400-normal.woff2';
import pfLatin700 from '@fontsource/playfair-display/files/playfair-display-latin-700-normal.woff2';
import pfLatinExt700 from '@fontsource/playfair-display/files/playfair-display-latin-ext-700-normal.woff2';
import pfLatin400i from '@fontsource/playfair-display/files/playfair-display-latin-400-italic.woff2';
import pfLatinExt400i from '@fontsource/playfair-display/files/playfair-display-latin-ext-400-italic.woff2';

const LATIN =
  'U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD';
const LATIN_EXT =
  'U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+0304,U+0308,U+0329,U+1D00-1DBF,U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C0,U+2113,U+2C60-2C7F,U+A720-A7FF';

type Face = {family: string; src: string; weight: string; style: 'normal' | 'italic'; range: string};

const faces: Face[] = [
  {family: 'Inter', src: interLatin400, weight: '400', style: 'normal', range: LATIN},
  {family: 'Inter', src: interLatinExt400, weight: '400', style: 'normal', range: LATIN_EXT},
  {family: 'Inter', src: interLatin600, weight: '600', style: 'normal', range: LATIN},
  {family: 'Inter', src: interLatinExt600, weight: '600', style: 'normal', range: LATIN_EXT},
  {family: 'Inter', src: interLatin800, weight: '800', style: 'normal', range: LATIN},
  {family: 'Inter', src: interLatinExt800, weight: '800', style: 'normal', range: LATIN_EXT},
  {family: 'Playfair Display', src: pfLatin400, weight: '400', style: 'normal', range: LATIN},
  {family: 'Playfair Display', src: pfLatinExt400, weight: '400', style: 'normal', range: LATIN_EXT},
  {family: 'Playfair Display', src: pfLatin700, weight: '700', style: 'normal', range: LATIN},
  {family: 'Playfair Display', src: pfLatinExt700, weight: '700', style: 'normal', range: LATIN_EXT},
  {family: 'Playfair Display', src: pfLatin400i, weight: '400', style: 'italic', range: LATIN},
  {family: 'Playfair Display', src: pfLatinExt400i, weight: '400', style: 'italic', range: LATIN_EXT},
];

let loaded = false;

/** Tüm yazı tiplerini yükler; yüklenene kadar render bekler. */
export const loadFonts = () => {
  if (loaded || typeof document === 'undefined') return;
  loaded = true;
  const handle = delayRender('Yazı tipleri yükleniyor');
  Promise.all(
    faces.map((f) =>
      new FontFace(f.family, `url(${f.src}) format('woff2')`, {weight: f.weight, style: f.style, unicodeRange: f.range})
        .load()
        .then((face) => document.fonts.add(face)),
    ),
  )
    .then(() => continueRender(handle))
    .catch((err) => {
      console.error('Yazı tipi yüklenemedi', err);
      continueRender(handle);
    });
};

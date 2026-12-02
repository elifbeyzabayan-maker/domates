import type {Scene, Sound} from '../../src/schema/scenario';

/**
 * `master` adımının saf (test edilebilir) kısmı: hangi sahnede hangi efekt çalacak ve
 * kodla üretilen müzik/efektlerin ffmpeg ifadeleri. Hiçbiri harici dosya kullanmaz
 * (lisans gerekmez); hepsi ffmpeg'in lavfi kaynaklarıyla sentezlenir.
 */

export type SfxType = 'hit' | 'whoosh' | 'wind' | 'rumble';
export type SfxEvent = {type: SfxType; start: number; duration: number};

/** Sahnenin efekti: açıkça verilen > otomatik (rakam kartı → hit, harita → whoosh). */
export const sceneSfx = (scene: Scene): SfxType | null => {
  if (scene.sfx === 'none') return null;
  if (scene.sfx) return scene.sfx;
  if (scene.visual?.kind === 'stat') return 'hit';
  if (scene.visual?.kind === 'map') return 'whoosh';
  return null;
};

/** Zaman çizelgesinden efekt olayları (saniye). hit/whoosh kısa, wind/rumble sahne boyunca. */
export const planSfx = (
  items: {scene: Scene; from: number; durationInFrames: number}[],
  fps: number,
): SfxEvent[] =>
  items.flatMap((it) => {
    const type = sceneSfx(it.scene);
    if (!type) return [];
    const start = it.from / fps;
    const sceneSeconds = it.durationInFrames / fps;
    const duration = type === 'hit' ? 1.4 : type === 'whoosh' ? 1.0 : sceneSeconds;
    return [{type, start, duration}];
  });

/** Konuşmaya göre seviyeler (dB). Müzik konuşma sırasında ayrıca sidechain ile kısılır. */
export const DEFAULT_MUSIC_LEVEL_DB = -18;
export const SFX_LEVEL_DB: Record<SfxType, number> = {hit: -10, whoosh: -14, wind: -16, rumble: -12};

/** Müzik: `duration` saniyelik kaynak filtresi (lavfi). Akor değişimlerinde genlik sıfıra iner → tık yok. */
export const musicSource = (kind: Exclude<Sound['music'], 'none'>, duration: number): string => {
  const d = duration.toFixed(2);
  if (kind === 'documentary') {
    // Am – F – C – G (8 sn), alçak drone + yumuşak pad + pembe gürültü "hava".
    const third = 'if(lt(mod(t,32),8),261.63,if(lt(mod(t,32),16),220.00,if(lt(mod(t,32),24),196.00,246.94)))';
    const root = 'if(lt(mod(t,32),8),110.00,if(lt(mod(t,32),16),87.31,if(lt(mod(t,32),24),130.81,98.00)))';
    const env = 'pow(sin(PI*mod(t,8)/8),2)';
    const drone = '0.22*sin(2*PI*55*t)+0.14*sin(2*PI*82.41*t)*(0.6+0.4*sin(2*PI*t/13))';
    const pad = `0.10*${env}*(sin(2*PI*${root}*t)+0.7*sin(2*PI*${third}*t)+0.35*sin(2*PI*2*${root}*t))`;
    return `aevalsrc='${drone}+${pad}':s=44100:d=${d},lowpass=f=1600,aecho=0.8:0.6:180|360:0.3|0.2,pan=stereo|c0=c0|c1=c0`;
  }
  // curious: pentatonik arpej (0,3 sn), yumuşak bas.
  const step = 'mod(floor(t/0.3),8)';
  const note = `if(eq(${step},0),523.25,if(eq(${step},1),659.25,if(eq(${step},2),783.99,if(eq(${step},3),659.25,if(eq(${step},4),587.33,if(eq(${step},5),698.46,if(eq(${step},6),880.00,698.46)))))))`;
  const pluck = `0.10*exp(-9*mod(t,0.3))*sin(2*PI*${note}*t)`;
  const bass = '0.10*sin(2*PI*if(lt(mod(t,9.6),4.8),130.81,110.00)*t)*(0.7+0.3*sin(2*PI*t/2.4))';
  return `aevalsrc='${pluck}+${bass}':s=44100:d=${d},lowpass=f=3200,aecho=0.8:0.5:300:0.25,pan=stereo|c0=c0|c1=c0`;
};

/** Efekt kaynak filtresi (lavfi), stereo. */
export const sfxSource = (type: SfxType, duration: number): string => {
  const d = duration.toFixed(2);
  const fadeOut = Math.max(0.1, duration - 0.6).toFixed(2);
  switch (type) {
    case 'hit':
      return `aevalsrc='0.9*exp(-4*t)*sin(2*PI*(48+60*exp(-18*t))*t)':s=44100:d=${d},pan=stereo|c0=c0|c1=c0`;
    case 'whoosh':
      return `anoisesrc=d=${d}:c=pink:a=0.6,highpass=f=400,lowpass=f=2800,afade=t=in:d=${(duration * 0.55).toFixed(2)},afade=t=out:st=${(duration * 0.55).toFixed(2)}:d=${(duration * 0.45).toFixed(2)},pan=stereo|c0=c0|c1=c0`;
    case 'wind':
      return `anoisesrc=d=${d}:c=brown:a=0.8,highpass=f=150,lowpass=f=900,tremolo=f=0.3:d=0.5,afade=t=in:d=1.2,afade=t=out:st=${fadeOut}:d=0.6,pan=stereo|c0=c0|c1=c0`;
    case 'rumble':
      return `anoisesrc=d=${d}:c=brown:a=0.9,lowpass=f=140,afade=t=in:d=1.5,afade=t=out:st=${fadeOut}:d=0.6,pan=stereo|c0=c0|c1=c0`;
  }
};

/** ffmpeg ebur128 özetinden entegre ses yüksekliği (LUFS). */
export const parseIntegratedLufs = (ebur128Log: string): number | null => {
  const summary = ebur128Log.split('Summary:').pop() ?? '';
  const m = summary.match(/I:\s*(-?[\d.]+)\s*LUFS/);
  return m ? Number(m[1]) : null;
};

import React from 'react';
import {AbsoluteFill, Easing, Img, interpolate, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import type {Visual} from '../schema/scenario';
import {FPS} from '../lib/timing';

type Doc = Extract<Visual, {kind: 'document'}>;

const HIGHLIGHT_SECONDS = 0.7;

/**
 * Gazete/belge sayfası: kâğıt koyu bir zeminde durur, kamera `from` bölgesinden `to` bölgesine yumuşakça kayar,
 * `highlights` satırları fosforlu kalemle soldan sağa çizilir. Bölgeler görsele göre 0–1 koordinatlardır.
 */
export const DocumentView: React.FC<{visual: Doc; durationInFrames: number}> = ({visual, durationInFrames}) => {
  const frame = useCurrentFrame();
  const {width: W, height: H} = useVideoConfig();
  const to = visual.to ?? visual.from;
  // Kamera sahnenin %10'u ile %55'i arasında hareket eder, sonra vurgunun okunması için durur
  const t = interpolate(frame, [durationInFrames * 0.1, durationInFrames * 0.55], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
    easing: Easing.inOut(Easing.cubic),
  });
  const lerp = (a: number, b: number) => a + (b - a) * t;
  // Yavaş ek yakınlaşma: durağan kalmasın
  const drift = interpolate(frame, [0, durationInFrames], [1, 1.04]);
  // Dikey (Short) kadrajda sayfa daha yakından: telefonda satırlar okunabilsin
  const portraitZoom = H > W ? 0.62 : 1;
  const w = (lerp(visual.from.w, to.w) * portraitZoom) / drift;
  const cx = lerp(visual.from.x, to.x);
  const cy = lerp(visual.from.y, to.y);
  const D = W / w; // görselin ekrandaki genişliği
  const Dh = D * visual.aspect;
  const left = W / 2 - cx * D;
  const top = H / 2 - cy * Dh;

  return (
    <AbsoluteFill style={{background: 'radial-gradient(ellipse at center, #2a241d 0%, #0d0b09 100%)', overflow: 'hidden'}}>
      <div
        style={{
          position: 'absolute',
          left,
          top,
          width: D,
          height: Dh,
          boxShadow: '0 30px 120px rgba(0,0,0,0.85)',
        }}
      >
        <Img src={staticFile(visual.src)} style={{width: '100%', height: '100%', display: 'block'}} />
        {(visual.highlights ?? []).map((h, i) => {
          const start = h.at * durationInFrames;
          const grow = interpolate(frame, [start, start + HIGHLIGHT_SECONDS * FPS], [0, 1], {
            extrapolateLeft: 'clamp',
            extrapolateRight: 'clamp',
            easing: Easing.out(Easing.quad),
          });
          if (grow <= 0) return null;
          return (
            <div
              key={i}
              style={{
                position: 'absolute',
                left: `${(h.x - h.w / 2) * 100}%`,
                top: `${(h.y - h.h / 2) * 100}%`,
                width: `${h.w * grow * 100}%`,
                height: `${h.h * 100}%`,
                background: 'rgba(255, 205, 40, 0.55)',
                mixBlendMode: 'multiply',
                borderRadius: 4,
              }}
            />
          );
        })}
      </div>
    </AbsoluteFill>
  );
};

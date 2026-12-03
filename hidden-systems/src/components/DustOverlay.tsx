import React from 'react';
import {AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig} from 'remotion';

/**
 * Yatay savrulan toz: iki katman fraktal gürültü farklı hızlarda kayar, sıcak bir tonla karışır.
 * Harici dosya yok; fırtına/rüzgâr sahnelerinde durağan fotoğrafa hareket katar.
 */
export const DustOverlay: React.FC<{intensity?: number}> = ({intensity = 1}) => {
  const frame = useCurrentFrame();
  const {width, height} = useVideoConfig();
  const fadeIn = interpolate(frame, [0, 20], [0, 1], {extrapolateRight: 'clamp'});
  const layer = (id: string, speed: number, freq: string, opacity: number, seed: number) => {
    const shift = (frame * speed) % width;
    return (
      <svg width={width * 2} height={height} style={{position: 'absolute', left: -shift, top: 0, opacity: opacity * intensity * fadeIn, mixBlendMode: 'screen'}}>
        <filter id={id} x="0" y="0" width="100%" height="100%">
          <feTurbulence type="fractalNoise" baseFrequency={freq} numOctaves={3} seed={seed} stitchTiles="stitch" />
          <feColorMatrix type="matrix" values="0 0 0 0 0.62  0 0 0 0 0.52  0 0 0 0 0.40  0 0 0 1.4 -0.45" />
        </filter>
        <rect width="100%" height="100%" filter={`url(#${id})`} />
      </svg>
    );
  };
  return (
    <AbsoluteFill style={{pointerEvents: 'none', overflow: 'hidden'}}>
      {layer('dust-far', 3, '0.004 0.012', 0.55, 3)}
      {layer('dust-near', 9, '0.010 0.030', 0.35, 11)}
    </AbsoluteFill>
  );
};

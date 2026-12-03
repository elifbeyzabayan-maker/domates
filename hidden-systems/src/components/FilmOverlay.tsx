import React from 'react';
import {AbsoluteFill, random, useCurrentFrame} from 'remotion';

/** Vinyet + hafif film greni. Harici dosya gerektirmez. */
export const FilmOverlay: React.FC<{grain?: boolean}> = ({grain = true}) => {
  const frame = useCurrentFrame();
  const seed = Math.floor(random(`grain-${Math.floor(frame / 2)}`) * 1000);
  return (
    <AbsoluteFill style={{pointerEvents: 'none'}}>
      <AbsoluteFill
        style={{background: 'radial-gradient(ellipse at center, rgba(0,0,0,0) 60%, rgba(0,0,0,0.42) 100%)'}}
      />
      {grain ? (
        <svg width="100%" height="100%" style={{position: 'absolute', opacity: 0.07, mixBlendMode: 'overlay'}}>
          <filter id={`grain-${seed}`}>
            <feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves={2} seed={seed} />
          </filter>
          <rect width="100%" height="100%" filter={`url(#grain-${seed})`} />
        </svg>
      ) : null}
    </AbsoluteFill>
  );
};

import React from 'react';
import {AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig} from 'remotion';
import {colors, fonts, unitFor} from '../theme';

/** Sol üstte beliren konu etiketi (image / narration sahneleri). */
export const LowerThird: React.FC<{text: string}> = ({text}) => {
  const frame = useCurrentFrame();
  const {width, height} = useVideoConfig();
  const u = unitFor(width, height);
  const x = interpolate(frame, [6, 24], [-30, 0], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  const o = interpolate(frame, [6, 24], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  return (
    <AbsoluteFill style={{padding: `${80 * u}px ${90 * u}px`}}>
      <div
        style={{
          display: 'inline-flex',
          alignSelf: 'flex-start',
          alignItems: 'center',
          gap: 18 * u,
          opacity: o,
          transform: `translateX(${x * u}px)`,
          backgroundColor: colors.captionBg,
          padding: `${12 * u}px ${26 * u}px ${12 * u}px ${16 * u}px`,
          borderRadius: 6 * u,
        }}
      >
        <div style={{width: 6 * u, height: 48 * u, backgroundColor: colors.accent}} />
        <div
          style={{
            fontFamily: fonts.sans,
            fontSize: 34 * u,
            fontWeight: 600,
            color: colors.text,
          }}
        >
          {text}
        </div>
      </div>
    </AbsoluteFill>
  );
};

import React from 'react';
import {AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {BRAND, colors, fonts, unitFor} from '../theme';

export const TitleText: React.FC<{title: string; kicker?: string}> = ({title, kicker}) => {
  kicker = kicker ?? BRAND;
  const frame = useCurrentFrame();
  const {fps, width, height} = useVideoConfig();
  const u = unitFor(width, height);
  const enter = spring({frame, fps, config: {damping: 200}, durationInFrames: 30});
  const line = interpolate(frame, [10, 40], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});

  return (
    <AbsoluteFill style={{justifyContent: 'center', alignItems: 'center', padding: 80 * u}}>
      <div style={{textAlign: 'center', opacity: enter, transform: `translateY(${(1 - enter) * 30 * u}px)`}}>
        <div
          style={{
            fontFamily: fonts.sans,
            fontSize: 26 * u,
            letterSpacing: 10 * u,
            color: colors.accent,
            fontWeight: 600,
          }}
        >
          {kicker}
        </div>
        <div
          style={{
            height: 2 * u,
            width: 220 * u * line,
            backgroundColor: colors.accent,
            margin: `${28 * u}px auto`,
          }}
        />
        <div
          style={{
            fontFamily: fonts.serif,
            fontSize: (width > height ? 104 : 92) * u,
            lineHeight: 1.1,
            color: colors.text,
            fontWeight: 700,
          }}
        >
          {title}
        </div>
      </div>
    </AbsoluteFill>
  );
};

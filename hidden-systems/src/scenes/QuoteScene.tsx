import React from 'react';
import {AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig} from 'remotion';
import {colors, fonts, unitFor} from '../theme';

export const QuoteText: React.FC<{text: string; attribution?: string}> = ({text, attribution}) => {
  const frame = useCurrentFrame();
  const {width, height} = useVideoConfig();
  const u = unitFor(width, height);
  const o = interpolate(frame, [0, 20], [0, 1], {extrapolateRight: 'clamp'});
  return (
    <AbsoluteFill style={{justifyContent: 'center', alignItems: 'center', padding: 140 * u, opacity: o}}>
      <div style={{maxWidth: 1400 * u, textAlign: 'center'}}>
        <div style={{fontFamily: fonts.serif, fontSize: 160 * u, color: colors.accent, lineHeight: 0.6}}>“</div>
        <div style={{fontFamily: fonts.serif, fontStyle: 'italic', fontSize: 64 * u, lineHeight: 1.3, color: colors.text}}>
          {text}
        </div>
        {attribution ? (
          <div style={{fontFamily: fonts.sans, fontSize: 30 * u, color: colors.muted, marginTop: 36 * u}}>
            — {attribution}
          </div>
        ) : null}
      </div>
    </AbsoluteFill>
  );
};

import React from 'react';
import {AbsoluteFill, Img, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import type {Visual as VisualSpec} from '../schema/scenario';
import {colors, fonts, unitFor} from '../theme';
import {formatCountable, parseCountable} from '../lib/countup';

type StatSpec = Extract<VisualSpec, {kind: 'stat'}>;

/** Büyük rakam kartı: önce (varsa) eski değer, üstü çizilir; sonra yeni değer belirir. */
export const StatCard: React.FC<{visual: StatSpec; durationInFrames: number}> = ({visual, durationInFrames}) => {
  const frame = useCurrentFrame();
  const {fps, width, height} = useVideoConfig();
  const u = unitFor(width, height);
  const hasFrom = Boolean(visual.from);
  const valueStart = hasFrom ? 30 : 6;
  const enter = spring({frame: frame - valueStart, fps, config: {damping: 200}, durationInFrames: 24});
  const fromIn = interpolate(frame, [0, 10], [0, 1], {extrapolateRight: 'clamp'});
  const strike = interpolate(frame, [14, 26], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  const zoom = interpolate(frame, [0, durationInFrames], [1.05, 1.15]);
  const vertical = height > width;
  // En uzun kelime kadrajın %88'ine sığsın (dikey formatta "WITHOUT" gibi uzun kelimeler taşmasın).
  // 0.75: kalın serif (W, M geniş) büyük harflerin yaklaşık genişlik/em oranı.
  const longestWord = Math.max(1, ...visual.value.split(/\s+/).map((w) => w.length));
  const maxText = width * 0.88;
  // Sayısal değerler ~1 sn içinde sıfırdan hedefe sayar (yavaşlayarak).
  const countable = parseCountable(visual.value);
  const countProgress = interpolate(frame - valueStart, [0, 32], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp', easing: (t) => 1 - Math.pow(1 - t, 3)});
  const valueSize = Math.min((hasFrom ? 190 : 260) * u, maxText / (longestWord * 0.75));

  return (
    <AbsoluteFill style={{backgroundColor: colors.background, overflow: 'hidden'}}>
      {visual.background ? (
        <Img
          src={staticFile(visual.background)}
          style={{width: '100%', height: '100%', objectFit: 'cover', transform: `scale(${zoom})`, filter: 'grayscale(0.6) blur(2px)'}}
        />
      ) : null}
      <AbsoluteFill style={{backgroundColor: 'rgba(8,10,13,0.78)'}} />
      <AbsoluteFill style={{justifyContent: 'center', alignItems: 'center', flexDirection: vertical ? 'column' : 'row', gap: 60 * u}}>
        {hasFrom ? (
          <div style={{position: 'relative', opacity: fromIn * interpolate(strike, [0, 1], [1, 0.45])}}>
            <span style={{fontFamily: fonts.serif, fontWeight: 700, fontSize: 150 * u, color: colors.muted}}>{visual.from}</span>
            <div style={{position: 'absolute', left: -8 * u, top: '52%', height: 8 * u, width: `${strike * 104}%`, backgroundColor: '#d9534f'}} />
          </div>
        ) : null}
        {hasFrom ? (
          <div style={{fontFamily: fonts.sans, fontSize: 90 * u, color: colors.accent, opacity: enter}}>{vertical ? '↓' : '→'}</div>
        ) : null}
        <div style={{textAlign: 'center', maxWidth: maxText, opacity: enter, transform: `scale(${interpolate(enter, [0, 1], [0.85, 1])})`}}>
          <div style={{fontFamily: fonts.serif, fontWeight: 700, fontSize: valueSize, lineHeight: 1, color: colors.text}}>
            {countable ? formatCountable(countable, countProgress) : visual.value}
          </div>
          {visual.label ? (
            <div style={{fontFamily: fonts.sans, fontWeight: 600, fontSize: 34 * u, letterSpacing: 8 * u, color: colors.accent, marginTop: 28 * u}}>
              {visual.label.toUpperCase()}
            </div>
          ) : null}
        </div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

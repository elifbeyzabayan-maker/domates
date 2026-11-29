import React from 'react';
import {AbsoluteFill, Sequence, interpolate, useCurrentFrame, useVideoConfig} from 'remotion';
import {Captions} from '../components/Captions';
import {FilmOverlay} from '../components/FilmOverlay';
import {captionCues, MAIN_CAPTION_CHARS} from '../lib/captions';
import {TEST_DURATION_FRAMES} from '../lib/timing';
import {TitleText} from '../scenes/TitleScene';
import {colors, fonts, unitFor} from '../theme';


const Grid: React.FC = () => {
  const frame = useCurrentFrame();
  const {width, height} = useVideoConfig();
  const u = unitFor(width, height);
  const nodes = Array.from({length: 7}, (_, i) => i);
  return (
    <AbsoluteFill style={{justifyContent: 'center', alignItems: 'center'}}>
      <svg width={1400 * u} height={500 * u} viewBox="0 0 1400 500">
        {nodes.slice(0, -1).map((i) => {
          const p = interpolate(frame, [i * 8, i * 8 + 20], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
          return (
            <line
              key={i}
              x1={100 + i * 200}
              y1={250 + (i % 2 ? -80 : 80)}
              x2={100 + i * 200 + 200 * p}
              y2={250 + (i % 2 ? -80 : 80) + ((i % 2 ? 160 : -160) * p)}
              stroke={colors.accent}
              strokeWidth={3}
            />
          );
        })}
        {nodes.map((i) => {
          const s = interpolate(frame, [i * 8, i * 8 + 12], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
          return <circle key={i} cx={100 + i * 200} cy={250 + (i % 2 ? -80 : 80)} r={18 * s} fill={colors.text} />;
        })}
      </svg>
      <div style={{position: 'absolute', bottom: 260 * u, fontFamily: fonts.sans, fontSize: 30 * u, color: colors.muted, letterSpacing: 4 * u}}>
        GÖRÜNMEYEN AĞLAR · TEST
      </div>
    </AbsoluteFill>
  );
};

const Counter: React.FC = () => {
  const frame = useCurrentFrame();
  const {fps, width, height} = useVideoConfig();
  const u = unitFor(width, height);
  return (
    <div style={{position: 'absolute', right: 40 * u, top: 30 * u, fontFamily: 'monospace', fontSize: 24 * u, color: colors.muted}}>
      {(frame / fps).toFixed(2)}s · {width}×{height} · {fps}fps
    </div>
  );
};

const narration = 'Her gün kullandığın sistemlerin çoğu görünmez. Bu kanal, onların nasıl çalıştığını anlatıyor.';

/** 10 saniyelik, harici dosya gerektirmeyen test kompozisyonu. */
export const TestComposition: React.FC = () => {
  const {fps} = useVideoConfig();
  const frame = useCurrentFrame();
  const fadeOut = interpolate(frame, [TEST_DURATION_FRAMES - 15, TEST_DURATION_FRAMES], [1, 0], {extrapolateLeft: 'clamp'});
  return (
    <AbsoluteFill style={{backgroundColor: colors.background, opacity: fadeOut}}>
      <Sequence durationInFrames={4 * fps}>
        <TitleText title="Hidden Systems" kicker="TEST YAYINI" />
      </Sequence>
      <Sequence from={4 * fps} durationInFrames={6 * fps}>
        <Grid />
        <Captions cues={captionCues(narration, 5.5, MAIN_CAPTION_CHARS)} />
      </Sequence>
      <FilmOverlay />
      <Counter />
    </AbsoluteFill>
  );
};

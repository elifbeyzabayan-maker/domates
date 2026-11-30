import React from 'react';
import {AbsoluteFill, Img, OffthreadVideo, interpolate, staticFile, useCurrentFrame} from 'remotion';
import type {Focus, Motion, Visual as VisualSpec} from '../schema/scenario';
import {colors} from '../theme';
import {FPS} from '../lib/timing';
import {StatCard} from './StatCard';
import {WorldMap} from './WorldMap';

const motionTransform = (motion: Motion, p: number) => {
  switch (motion) {
    case 'zoom-in':
      return `scale(${interpolate(p, [0, 1], [1, 1.12])})`;
    case 'zoom-out':
      return `scale(${interpolate(p, [0, 1], [1.12, 1])})`;
    case 'pan-left':
      return `scale(1.12) translateX(${interpolate(p, [0, 1], [3, -3])}%)`;
    case 'pan-right':
      return `scale(1.12) translateX(${interpolate(p, [0, 1], [-3, 3])}%)`;
    case 'none':
      return 'none';
  }
};

/**
 * Sahnenin arka plan görseli. Görsel Ken Burns hareketiyle oynatılır; `focus`
 * hem kırpma (object-position) hem de yakınlaşma merkezidir — dikey kırpmada
 * önemli bölgenin kadrajda kalmasını sağlar.
 */
export const Visual: React.FC<{
  visual: VisualSpec | undefined;
  durationInFrames: number;
  focus?: Focus;
  blur?: number;
  dim?: number;
}> = ({visual, durationInFrames, focus, blur = 0, dim = 0.25}) => {
  const frame = useCurrentFrame();
  if (visual?.kind === 'map') return <WorldMap visual={visual} durationInFrames={durationInFrames} />;
  if (visual?.kind === 'stat') return <StatCard visual={visual} durationInFrames={durationInFrames} />;
  const p = Math.min(1, Math.max(0, frame / Math.max(1, durationInFrames)));
  const f = focus ?? (visual && 'focus' in visual ? visual.focus : undefined) ?? {x: 0.5, y: 0.5};
  const position = `${f.x * 100}% ${f.y * 100}%`;
  const filter = blur ? `blur(${blur}px)` : undefined;

  let content: React.ReactNode;
  if (!visual || visual.kind === 'color') {
    content = <AbsoluteFill style={{backgroundColor: visual?.color ?? colors.background}} />;
  } else if (visual.kind === 'image') {
    content = (
      <Img
        src={staticFile(visual.src)}
        style={{
          width: '100%',
          height: '100%',
          objectFit: 'cover',
          objectPosition: position,
          transformOrigin: position,
          transform: motionTransform(visual.motion ?? 'zoom-in', p),
          filter,
        }}
      />
    );
  } else {
    content = (
      <OffthreadVideo
        src={staticFile(visual.src)}
        startFrom={Math.round((visual.startAtSeconds ?? 0) * FPS)}
        muted
        style={{width: '100%', height: '100%', objectFit: 'cover', objectPosition: position, filter}}
      />
    );
  }

  return (
    <AbsoluteFill style={{backgroundColor: colors.background, overflow: 'hidden'}}>
      {content}
      {dim > 0 ? <AbsoluteFill style={{backgroundColor: `rgba(0,0,0,${dim})`}} /> : null}
    </AbsoluteFill>
  );
};

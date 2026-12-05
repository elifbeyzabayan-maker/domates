import React from 'react';
import {AbsoluteFill, Img, OffthreadVideo, Sequence, interpolate, staticFile, useCurrentFrame} from 'remotion';

const isVideo = (src: string) => /\.(mp4|webm|mov)$/i.test(src);
import type {Focus, Motion, Visual as VisualSpec} from '../schema/scenario';
import {colors} from '../theme';
import {FPS} from '../lib/timing';
import {StatCard} from './StatCard';
import {WorldMap} from './WorldMap';
import {DocumentView} from './DocumentView';

const motionTransform = (motion: Motion, p: number) => {
  switch (motion) {
    // Hareketler bilinçli olarak belirgin: yakınlaşma + hafif çapraz kayma (durağan his olmasın).
    case 'zoom-in':
      return `scale(${interpolate(p, [0, 1], [1.02, 1.2])}) translate(${interpolate(p, [0, 1], [0, -1.5])}%, ${interpolate(p, [0, 1], [0, -1])}%)`;
    case 'zoom-out':
      return `scale(${interpolate(p, [0, 1], [1.2, 1.02])}) translate(${interpolate(p, [0, 1], [-1.5, 0])}%, ${interpolate(p, [0, 1], [1, 0])}%)`;
    case 'pan-left':
      return `scale(1.16) translate(${interpolate(p, [0, 1], [4.5, -4.5])}%, ${interpolate(p, [0, 1], [-1, 1])}%)`;
    case 'pan-right':
      return `scale(1.16) translate(${interpolate(p, [0, 1], [-4.5, 4.5])}%, ${interpolate(p, [0, 1], [1, -1])}%)`;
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
}> = ({visual, durationInFrames, focus, blur = 0, dim = 0.12}) => {
  const frame = useCurrentFrame();
  if (visual?.kind === 'map') return <WorldMap visual={visual} durationInFrames={durationInFrames} />;
  if (visual?.kind === 'stat') return <StatCard visual={visual} durationInFrames={durationInFrames} />;
  if (visual?.kind === 'document') return <DocumentView visual={visual} durationInFrames={durationInFrames} />;
  const p = Math.min(1, Math.max(0, frame / Math.max(1, durationInFrames)));
  const f = focus ?? (visual && 'focus' in visual ? visual.focus : undefined) ?? {x: 0.5, y: 0.5};
  const position = `${f.x * 100}% ${f.y * 100}%`;
  const filter = blur ? `blur(${blur}px)` : undefined;

  let content: React.ReactNode;
  if (!visual || visual.kind === 'color') {
    content = <AbsoluteFill style={{backgroundColor: visual?.color ?? colors.background}} />;
  } else if (visual.kind === 'image') {
    // Birden fazla görsel: sahne süresi eşit dilimlere bölünür, dilimler arası çapraz geçiş.
    // Her dilim kendi hareketini alır (sırayla değişir), böylece uzun sahneler durağan kalmaz.
    const srcs = [visual.src, ...(visual.more ?? [])];
    const n = srcs.length;
    const slice = durationInFrames / n;
    const fade = Math.min(15, slice / 3);
    const base = visual.motion ?? 'zoom-in';
    const cycle: Motion[] = [base, base === 'zoom-in' ? 'pan-right' : 'zoom-in', 'zoom-out', 'pan-left'];
    content = (
      <>
        {srcs.map((src, i) => {
          const start = i * slice;
          const end = start + slice;
          const local = Math.min(1, Math.max(0, (frame - start) / Math.max(1, slice)));
          const opacity =
            n === 1
              ? 1
              : interpolate(frame, [start - fade, start, end - fade, end], [i === 0 ? 1 : 0, 1, 1, i === n - 1 ? 1 : 0], {
                  extrapolateLeft: 'clamp',
                  extrapolateRight: 'clamp',
                });
          if (opacity <= 0) return null;
          if (isVideo(src)) {
            // Video dilimi kendi başlangıcından oynamaya başlar; hafif yakınlaşma kenarları gizler.
            return (
              <Sequence key={src + i} from={Math.max(0, Math.round(start - fade))} layout="none">
                <OffthreadVideo
                  src={staticFile(src)}
                  muted
                  style={{
                    position: 'absolute',
                    inset: 0,
                    width: '100%',
                    height: '100%',
                    objectFit: 'cover',
                    objectPosition: position,
                    transform: `scale(${interpolate(local, [0, 1], [1.04, 1.1])})`,
                    transformOrigin: position,
                    filter,
                    opacity,
                  }}
                />
              </Sequence>
            );
          }
          return (
            <Img
              key={src + i}
              src={staticFile(src)}
              style={{
                position: 'absolute',
                inset: 0,
                width: '100%',
                height: '100%',
                objectFit: 'cover',
                objectPosition: position,
                transformOrigin: position,
                transform: motionTransform(n === 1 ? base : cycle[i % cycle.length], n === 1 ? p : local),
                filter,
                opacity,
              }}
            />
          );
        })}
      </>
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

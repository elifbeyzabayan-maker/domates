import React from 'react';
import {AbsoluteFill, useCurrentFrame, useVideoConfig} from 'remotion';
import type {Cue} from '../lib/captions';
import {colors, fonts, unitFor} from '../theme';

export type CaptionPosition = 'top' | 'center' | 'bottom';

/** Sahnenin başına göre zamanlanmış altyazıyı gösterir. */
export const Captions: React.FC<{
  cues: Cue[];
  position?: CaptionPosition;
  size?: 'normal' | 'large';
  /** Altyazı alanının dikey sınırları (ör. split düzeninde alt yarı) */
  area?: {top: string; bottom: string};
}> = ({cues, position = 'bottom', size = 'normal', area}) => {
  const frame = useCurrentFrame();
  const {fps, width, height} = useVideoConfig();
  const t = frame / fps;
  const cue = cues.find((c) => t >= c.start && t < c.end);
  if (!cue) return null;

  const u = unitFor(width, height);
  // Shorts (large): telefonda okunacak kadar büyük ve kalın; kısa parçalarla (SHORT_CAPTION_CHARS) birlikte çalışır.
  const fontSize = (size === 'large' ? 86 : 44) * u;
  const justify = position === 'top' ? 'flex-start' : position === 'center' ? 'center' : 'flex-end';
  // Dikey videoda YouTube Shorts arayüzü alttaki ~%20'yi kaplar; altyazı onun üstünde kalır.
  const vertical = height > width;
  const bottomPad = vertical && !area ? height * 0.2 : 90 * u;
  const topPad = vertical && !area ? height * 0.12 : 90 * u;

  return (
    <AbsoluteFill
      style={{
        ...(area ? {top: area.top, bottom: area.bottom, height: 'auto'} : {}),
        justifyContent: justify,
        alignItems: 'center',
        padding: `${topPad}px ${70 * u}px ${bottomPad}px`,
      }}
    >
      <div
        style={{
          fontFamily: fonts.sans,
          fontSize,
          fontWeight: size === 'large' ? 800 : 600,
          lineHeight: 1.3,
          color: colors.text,
          textAlign: 'center',
          backgroundColor: size === 'large' ? 'rgba(8,10,13,0.55)' : colors.captionBg,
          textShadow: size === 'large' ? '0 0 6px rgba(0,0,0,0.9), 0 4px 24px rgba(0,0,0,0.85)' : undefined,
          WebkitTextStroke: size === 'large' ? `${2 * u}px rgba(0,0,0,0.6)` : undefined,
          padding: `${12 * u}px ${24 * u}px`,
          borderRadius: 8 * u,
          maxWidth: '92%',
        }}
      >
        {size === 'large' && cue.words?.length
          ? cue.words.map((w, i) => (
              <span key={i} style={{color: t >= w.s && t < (cue.words![i + 1]?.s ?? cue.end) ? '#ffd23f' : undefined}}>
                {w.w}
                {i < cue.words!.length - 1 ? ' ' : ''}
              </span>
            ))
          : cue.text}
      </div>
    </AbsoluteFill>
  );
};

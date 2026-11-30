import React from 'react';
import {AbsoluteFill, Img, staticFile} from 'remotion';
import {colors, fonts} from '../theme';

/**
 * YouTube küçük resmi (1280x720). Tek odak noktası + en fazla 4 kelimelik başlık.
 * Kurallar: yüksek kontrast, yüz/marka yok, başlıkla aynı cümleyi tekrar etmez.
 */
export type ThumbnailProps = {
  background: string | null;
  /** object-position (ör. "50% 40%") */
  position?: string;
  zoom?: number;
  /** Satırlar; *yıldızlı* kelime vurgu renginde */
  lines: string[];
  align?: 'left' | 'right';
  /** Görsel üzerinde kırmızı halka (yüzde koordinatlar) */
  circle?: {x: number; y: number; r: number} | null;
  /** Kırmızı "engel" çizgisi (yüzde koordinatlar) */
  slash?: {x1: number; y1: number; x2: number; y2: number} | null;
  tag?: string;
};

const RED = '#e5484d';

const renderLine = (line: string) =>
  line.split(/(\*[^*]+\*)/).map((part, i) =>
    part.startsWith('*') ? (
      <span key={i} style={{color: RED}}>{part.slice(1, -1)}</span>
    ) : (
      <span key={i}>{part}</span>
    ),
  );

export const Thumbnail: React.FC<ThumbnailProps> = ({background, position = '50% 50%', zoom = 1, lines, align = 'left', circle, slash, tag = 'HIDDEN SYSTEMS'}) => (
  <AbsoluteFill style={{backgroundColor: colors.background, overflow: 'hidden'}}>
    {background ? (
      <Img
        src={staticFile(background)}
        style={{width: '100%', height: '100%', objectFit: 'cover', objectPosition: position, transform: `scale(${zoom})`, transformOrigin: position, filter: 'contrast(1.15) saturate(1.1)'}}
      />
    ) : null}
    {/* Metin tarafını karart */}
    <AbsoluteFill
      style={{
        background: `linear-gradient(${align === 'left' ? '90deg' : '270deg'}, rgba(5,7,10,0.92) 0%, rgba(5,7,10,0.75) 38%, rgba(5,7,10,0) 70%)`,
      }}
    />
    <svg width={1280} height={720} style={{position: 'absolute'}}>
      {circle ? (
        <circle cx={(circle.x / 100) * 1280} cy={(circle.y / 100) * 720} r={(circle.r / 100) * 720} fill="none" stroke={RED} strokeWidth={10} />
      ) : null}
      {slash ? (
        <line x1={(slash.x1 / 100) * 1280} y1={(slash.y1 / 100) * 720} x2={(slash.x2 / 100) * 1280} y2={(slash.y2 / 100) * 720} stroke={RED} strokeWidth={18} strokeLinecap="round" />
      ) : null}
    </svg>
    <AbsoluteFill style={{justifyContent: 'center', alignItems: align === 'left' ? 'flex-start' : 'flex-end', padding: '0 70px'}}>
      <div style={{textAlign: align}}>
        <div style={{fontFamily: fonts.sans, fontWeight: 600, fontSize: 26, letterSpacing: 8, color: colors.accent, marginBottom: 18}}>{tag}</div>
        {lines.map((l, i) => (
          <div key={i} style={{fontFamily: fonts.sans, fontWeight: 800, fontSize: 112, lineHeight: 1.0, color: '#ffffff', textShadow: '0 6px 30px rgba(0,0,0,0.7)', letterSpacing: -2}}>
            {renderLine(l)}
          </div>
        ))}
      </div>
    </AbsoluteFill>
  </AbsoluteFill>
);

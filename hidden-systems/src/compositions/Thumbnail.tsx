import React from 'react';
import {AbsoluteFill, Img, staticFile} from 'remotion';
import {colors, fonts} from '../theme';

/**
 * YouTube küçük resmi (1280x720). Tek odak noktası + en fazla 3-4 kelimelik başlık.
 * Kurallar: yüksek kontrast, telefonda (168x94) okunur yazı, yazı yüzün üstüne binmez,
 * başlıkla aynı cümleyi tekrar etmez. Siyah-beyaz arşiv fotoğrafları `tint` ile renk tonlanır.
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
  /** Üstteki küçük marka/konu etiketi; boş dize gizler */
  tag?: string;
  /** Renk tonlama (gradient map): gölgeler → ışıklar */
  tint?: 'none' | 'amber' | 'cold' | 'blood' | 'sepia';
  /** Kenarları karart (odak ortaya/öznenin üstüne) */
  vignette?: boolean;
  /** Başlık yazı boyutu (px) */
  fontSize?: number;
  /** Vurgulu kelime: renkli yazı ya da renkli kutu içinde koyu yazı */
  highlight?: 'color' | 'box';
  /** Yazının üstünde küçük kutulu etiket (ör. "1888") */
  badge?: string;
  /** İkinci görsel: kenarlıklı yuvarlak ya da kare küçük resim (yüzde koordinat, boyut px) */
  inset?: {src: string; x: number; y: number; size: number; shape?: 'circle' | 'square'; position?: string} | null;
  /** Metin tarafındaki karartmanın gücü (0-1) */
  shade?: number;
  /** Yazının dikey konumu; top/bottom'da o kenar da karartılır */
  valign?: 'top' | 'center' | 'bottom';
  /** Tonlamada görsel kontrastı (varsayılan 1.35; açık tonlu fotoğraflarda düşür) */
  contrast?: number;
};

const RED = '#e5484d';
const YELLOW = '#ffd23f';

/** [gölge rengi (screen), ışık rengi (multiply)] */
const TINTS: Record<string, [string, string]> = {
  amber: ['#2a0f02', '#ffb15c'],
  cold: ['#06141f', '#bfe2ff'],
  blood: ['#1c0303', '#ff9a7a'],
  sepia: ['#1d1206', '#f3d3a4'],
};

const renderLine = (line: string, highlight: 'color' | 'box', accent: string) =>
  line.split(/(\*[^*]+\*)/).map((part, i) =>
    part.startsWith('*') ? (
      highlight === 'box' ? (
        <span key={i} style={{background: accent, color: '#0b0b0b', padding: '0 14px', textShadow: 'none', boxDecorationBreak: 'clone'}}>{part.slice(1, -1)}</span>
      ) : (
        <span key={i} style={{color: accent}}>{part.slice(1, -1)}</span>
      )
    ) : (
      <span key={i}>{part}</span>
    ),
  );

export const Thumbnail: React.FC<ThumbnailProps> = ({
  background,
  position = '50% 50%',
  zoom = 1,
  lines,
  align = 'left',
  circle,
  slash,
  tag = 'HIDDEN SYSTEMS',
  tint = 'none',
  vignette = false,
  fontSize = 112,
  highlight = 'color',
  badge,
  inset,
  shade = 1,
  valign = 'center',
  contrast = 1.35,
}) => {
  const t = TINTS[tint];
  const accent = highlight === 'box' ? YELLOW : RED;
  const dir = align === 'left' ? '90deg' : '270deg';
  return (
    <AbsoluteFill style={{backgroundColor: colors.background, overflow: 'hidden'}}>
      {background ? (
        <Img
          src={staticFile(background)}
          style={{
            width: '100%',
            height: '100%',
            objectFit: 'cover',
            objectPosition: position,
            transform: `scale(${zoom})`,
            transformOrigin: position,
            filter: t ? `grayscale(1) contrast(${contrast}) brightness(1.05)` : 'contrast(1.15) saturate(1.1)',
          }}
        />
      ) : null}
      {t ? (
        <>
          <AbsoluteFill style={{background: t[1], mixBlendMode: 'multiply'}} />
          <AbsoluteFill style={{background: t[0], mixBlendMode: 'screen'}} />
        </>
      ) : null}
      {vignette ? (
        <AbsoluteFill style={{background: 'radial-gradient(ellipse at 50% 45%, rgba(0,0,0,0) 45%, rgba(0,0,0,0.65) 100%)'}} />
      ) : null}
      {/* Metin tarafını karart */}
      <AbsoluteFill
        style={{
          background: `linear-gradient(${dir}, rgba(5,7,10,${0.92 * shade}) 0%, rgba(5,7,10,${0.7 * shade}) 36%, rgba(5,7,10,0) 66%)`,
        }}
      />
      {valign !== 'center' ? (
        <AbsoluteFill
          style={{background: `linear-gradient(${valign === 'bottom' ? '0deg' : '180deg'}, rgba(5,7,10,${0.9 * shade}) 0%, rgba(5,7,10,${0.55 * shade}) 30%, rgba(5,7,10,0) 55%)`}}
        />
      ) : null}
      <svg width={1280} height={720} style={{position: 'absolute'}}>
        {circle ? (
          <circle cx={(circle.x / 100) * 1280} cy={(circle.y / 100) * 720} r={(circle.r / 100) * 720} fill="none" stroke={RED} strokeWidth={10} />
        ) : null}
        {slash ? (
          <line x1={(slash.x1 / 100) * 1280} y1={(slash.y1 / 100) * 720} x2={(slash.x2 / 100) * 1280} y2={(slash.y2 / 100) * 720} stroke={RED} strokeWidth={18} strokeLinecap="round" />
        ) : null}
      </svg>
      {inset ? (
        <div
          style={{
            position: 'absolute',
            left: `${inset.x}%`,
            top: `${inset.y}%`,
            width: inset.size,
            height: inset.size,
            transform: 'translate(-50%, -50%)',
            borderRadius: inset.shape === 'square' ? 8 : '50%',
            border: '8px solid #ffffff',
            boxShadow: '0 12px 40px rgba(0,0,0,0.7)',
            overflow: 'hidden',
            background: '#000',
          }}
        >
          <Img src={staticFile(inset.src)} style={{width: '100%', height: '100%', objectFit: 'cover', objectPosition: inset.position ?? '50% 50%'}} />
        </div>
      ) : null}
      <AbsoluteFill
        style={{
          justifyContent: valign === 'top' ? 'flex-start' : valign === 'bottom' ? 'flex-end' : 'center',
          alignItems: align === 'left' ? 'flex-start' : 'flex-end',
          padding: valign === 'center' ? '0 64px' : '48px 64px',
        }}
      >
        <div style={{textAlign: align, display: 'flex', flexDirection: 'column', alignItems: align === 'left' ? 'flex-start' : 'flex-end'}}>
          {tag ? (
            <div style={{fontFamily: fonts.sans, fontWeight: 600, fontSize: 26, letterSpacing: 8, color: colors.accent, marginBottom: 18}}>{tag}</div>
          ) : null}
          {badge ? (
            <div style={{fontFamily: fonts.sans, fontWeight: 800, fontSize: 44, color: '#0b0b0b', background: '#ffffff', padding: '2px 16px', marginBottom: 18, letterSpacing: 1}}>{badge}</div>
          ) : null}
          {lines.map((l, i) => (
            <div
              key={i}
              style={{
                fontFamily: fonts.sans,
                fontWeight: 800,
                fontSize,
                lineHeight: 1.02,
                color: '#ffffff',
                letterSpacing: -2,
                textShadow: '0 0 4px rgba(0,0,0,0.9), 0 6px 30px rgba(0,0,0,0.8)',
                WebkitTextStroke: '2px rgba(0,0,0,0.55)',
                paintOrder: 'stroke fill',
                marginTop: highlight === 'box' && i > 0 ? 10 : 0,
              }}
            >
              {renderLine(l, highlight, accent)}
            </div>
          ))}
        </div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

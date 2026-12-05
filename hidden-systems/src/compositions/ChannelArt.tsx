import React from 'react';
import {AbsoluteFill, Img, staticFile} from 'remotion';
import {colors, fonts} from '../theme';

/**
 * Kanal görselleri (Kanal 1 · Hidden Systems).
 * Banner 2560x1440: her cihazda görünen güvenli alan ortadaki 1546x423; yazılar yalnızca orada.
 * Arka plan: bölümlerden kamu malı arşiv görüntüleri (soldan sağa kronolojik), tek renk tonu + altın "sistem" çizgileri.
 */
const GOLD = colors.accent;
const PANELS: {src: string; pos?: string; zoom?: number}[] = [
  {src: 'img/loc-2017656987.jpg', pos: '50% 60%'},
  {src: 'img/loc-2016817039.jpg', pos: '45% 45%', zoom: 1.25},
  {src: 'img/loc-2017760335.jpg', pos: '64% 62%', zoom: 1.6},
  {src: 'img/loc-2017768824.jpg', pos: '62% 60%', zoom: 1.15},
  {src: 'img/nasa-iss013e44847.jpg', pos: '50% 45%'},
  {src: 'img/loc-2017880859.jpg', pos: '45% 55%'},
];

/** Paneller arası eğik kesim: her panel komşusunun üstüne biraz taşar */
const Collage: React.FC<{w: number; h: number}> = ({w, h}) => {
  const pw = w / PANELS.length;
  const skew = h * 0.12;
  return (
    <AbsoluteFill>
      {PANELS.map((p, i) => {
        const x0 = i * pw;
        const last = i === PANELS.length - 1;
        const clip = `polygon(${i === 0 ? 0 : skew}px 0, ${pw + skew + (last ? skew : 0)}px 0, ${pw + (last ? skew * 2 : 0)}px 100%, 0 100%)`;
        return (
          <div key={p.src} style={{position: 'absolute', left: x0 - (i === 0 ? 0 : skew / 2), top: 0, width: pw + skew + (i === PANELS.length - 1 ? skew : 0), height: h, clipPath: clip, overflow: 'hidden'}}>
            <Img
              src={staticFile(p.src)}
              style={{
                width: '100%',
                height: '100%',
                objectFit: 'cover',
                objectPosition: p.pos,
                transform: `scale(${p.zoom ?? 1.05})`,
                filter: 'grayscale(1) sepia(0.55) contrast(1.15) brightness(0.62)',
              }}
            />
          </div>
        );
      })}
      {/* Panel kenarlarında ince altın çizgiler */}
      <svg width={w} height={h} style={{position: 'absolute', inset: 0}}>
        {PANELS.slice(1).map((_, i) => {
          const x = (i + 1) * pw;
          return <line key={i} x1={x + skew / 2} y1={0} x2={x - skew / 2} y2={h} stroke={GOLD} strokeOpacity={0.55} strokeWidth={3} />;
        })}
      </svg>
    </AbsoluteFill>
  );
};

/** "Gizli sistem" motifi: düğümler ve onları bağlayan ince çizgiler */
const Network: React.FC<{w: number; h: number; nodes: [number, number][]; edges: [number, number][]}> = ({w, h, nodes, edges}) => (
  <svg width={w} height={h} style={{position: 'absolute', inset: 0}}>
    {edges.map(([a, b], i) => (
      <line key={i} x1={nodes[a][0] * w} y1={nodes[a][1] * h} x2={nodes[b][0] * w} y2={nodes[b][1] * h} stroke={GOLD} strokeOpacity={0.6} strokeWidth={2.5} strokeDasharray="10 8" />
    ))}
    {nodes.map(([x, y], i) => (
      <g key={i}>
        <circle cx={x * w} cy={y * h} r={16} fill="none" stroke={GOLD} strokeOpacity={0.5} strokeWidth={2} />
        <circle cx={x * w} cy={y * h} r={6} fill={GOLD} />
      </g>
    ))}
  </svg>
);

export const ChannelBanner: React.FC = () => {
  const W = 2560;
  const H = 1440;
  const nodes: [number, number][] = [
    [0.08, 0.3], [0.2, 0.62], [0.33, 0.27], [0.67, 0.72], [0.8, 0.33], [0.93, 0.66], [0.27, 0.78], [0.74, 0.22],
  ];
  const edges: [number, number][] = [[0, 1], [1, 2], [2, 6], [1, 6], [3, 4], [4, 5], [3, 5], [4, 7]];
  return (
    <AbsoluteFill style={{backgroundColor: colors.background}}>
      <Collage w={W} h={H} />
      <Network w={W} h={H} nodes={nodes} edges={edges} />
      {/* Orta şeridi karart: yazının okunması için */}
      <AbsoluteFill
        style={{background: 'radial-gradient(ellipse 34% 26% at 50% 50%, rgba(8,10,13,0.94) 0%, rgba(8,10,13,0.78) 55%, rgba(8,10,13,0) 100%)'}}
      />
      <AbsoluteFill style={{justifyContent: 'center', alignItems: 'center', textAlign: 'center'}}>
        <div style={{fontFamily: fonts.sans, fontWeight: 600, fontSize: 30, letterSpacing: 14, color: GOLD, marginBottom: 14}}>DOCUMENTARIES</div>
        <div style={{fontFamily: fonts.serif, fontWeight: 700, fontSize: 136, lineHeight: 1, color: colors.text, letterSpacing: 4}}>
          HIDDEN SYSTEMS
        </div>
        <div style={{width: 520, height: 3, background: GOLD, margin: '30px 0 26px'}} />
        <div style={{fontFamily: fonts.sans, fontWeight: 500, fontSize: 40, color: colors.text, opacity: 0.92}}>
          The forces behind history&apos;s turning points
        </div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

export const ChannelAvatar: React.FC = () => {
  const S = 800;
  const nodes: [number, number][] = [[0.3, 0.3], [0.7, 0.3], [0.3, 0.7], [0.7, 0.7]];
  return (
    <AbsoluteFill style={{background: `radial-gradient(circle at 50% 45%, ${colors.surface} 0%, ${colors.background} 75%)`}}>
      <div style={{opacity: 0.55}}><Network w={S} h={S} nodes={nodes} edges={[[0, 1], [2, 3], [0, 2], [1, 3]]} /></div>
      <svg width={S} height={S} style={{position: 'absolute', inset: 0}}>
        <circle cx={S / 2} cy={S / 2} r={330} fill="none" stroke={GOLD} strokeWidth={10} />
      </svg>
      <AbsoluteFill style={{justifyContent: 'center', alignItems: 'center'}}>
        <div style={{fontFamily: fonts.serif, fontWeight: 700, fontSize: 300, color: colors.text, letterSpacing: -6, lineHeight: 1}}>
          H<span style={{color: GOLD}}>S</span>
        </div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

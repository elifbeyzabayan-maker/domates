import React, {useMemo} from 'react';
import {AbsoluteFill, Easing, interpolate, useCurrentFrame, useVideoConfig} from 'remotion';
import {geoMercator, geoPath} from 'd3-geo';
import {feature, mesh} from 'topojson-client';
import type {GeometryCollection, Topology} from 'topojson-specification';
import countriesTopo from 'world-atlas/countries-50m.json';
import type {Visual as VisualSpec} from '../schema/scenario';
import {colors, fonts, unitFor} from '../theme';

/**
 * Animasyonlu dünya haritası — Natural Earth verisi (kamu malı, world-atlas paketi).
 * Kamera `view` → `viewEnd` arasında yavaşça hareket eder; rotalar sahne boyunca çizilir.
 */
type MapSpec = Extract<VisualSpec, {kind: 'map'}>;

const topo = countriesTopo as unknown as Topology<{countries: GeometryCollection}>;
const LAND = feature(topo, topo.objects.countries);
const BORDERS = mesh(topo, topo.objects.countries, (a, b) => a !== b);

const MAP_COLORS = {
  ocean: '#0b1118',
  land: '#1c2530',
  coast: '#33414f',
  border: 'rgba(154,160,166,0.18)',
  accent: colors.accent,
  alert: '#d9534f',
  muted: colors.muted,
} as const;

const PAPER_COLORS = {
  ocean: '#c9c2ad',
  land: '#efe4c8',
  coast: '#6b5a40',
  border: 'rgba(90,70,45,0.45)',
  accent: '#8a5a12',
  alert: '#a3261f',
  muted: '#5b5246',
} as const;

const DEFAULT_VIEW = {center: [30, 20] as [number, number], zoom: 1};

export const WorldMap: React.FC<{visual: MapSpec; durationInFrames: number}> = ({visual, durationInFrames}) => {
  const frame = useCurrentFrame();
  const {width, height} = useVideoConfig();
  const u = unitFor(width, height);
  const paper = visual.theme === 'paper';
  const C = paper ? PAPER_COLORS : MAP_COLORS;
  const p = interpolate(frame, [0, Math.max(1, durationInFrames - 1)], [0, 1], {
    extrapolateRight: 'clamp',
    easing: Easing.inOut(Easing.cubic),
  });

  const start = visual.view ?? DEFAULT_VIEW;
  const end = visual.viewEnd ?? start;
  // Yakınlaştırma logaritmik ölçekte enterpolasyon (doğal hissettirir)
  const zoom = Math.exp(interpolate(p, [0, 1], [Math.log(start.zoom), Math.log(end.zoom)]));
  const center: [number, number] = [
    interpolate(p, [0, 1], [start.center[0], end.center[0]]),
    interpolate(p, [0, 1], [start.center[1], end.center[1]]),
  ];

  const path = useMemo(() => {
    const projection = geoMercator()
      .scale((Math.max(width, height) / (2 * Math.PI)) * zoom)
      .center(center)
      .translate([width / 2, height / 2]);
    return {gen: geoPath(projection), project: projection};
  }, [width, height, zoom, center[0], center[1]]);

  const landD = path.gen(LAND) ?? '';
  const bordersD = path.gen(BORDERS) ?? '';

  return (
    <AbsoluteFill style={{backgroundColor: C.ocean}}>
      <svg width={width} height={height}>
        <path d={landD} fill={C.land} stroke={C.coast} strokeWidth={1.2 * u} />
        <path d={bordersD} fill="none" stroke={C.border} strokeWidth={0.8 * u} />
        {(visual.routes ?? []).map((r, i) => {
          const d = path.gen({type: 'LineString', coordinates: r.points}) ?? '';
          const t = interpolate(frame / durationInFrames, [r.drawFrom ?? 0.1, r.drawTo ?? 0.7], [0, 1], {
            extrapolateLeft: 'clamp',
            extrapolateRight: 'clamp',
            easing: Easing.inOut(Easing.quad),
          });
          const color = C[r.color ?? 'accent'];
          return (
            <g key={i}>
              <path d={d} fill="none" stroke={color} strokeOpacity={0.25} strokeWidth={10 * u} pathLength={1}
                strokeDasharray="1" strokeDashoffset={1 - t} strokeLinecap="round" />
              <path d={d} fill="none" stroke={color} strokeWidth={3.5 * u} pathLength={1}
                strokeDasharray="1" strokeDashoffset={1 - t} strokeLinecap="round" />
            </g>
          );
        })}
        {(visual.markers ?? []).map((m, i) => {
          const xy = path.project(m.at);
          if (!xy) return null;
          const color = C[m.color ?? 'accent'];
          const appear = interpolate(frame, [8 + i * 6, 20 + i * 6], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
          const pulse = m.pulse ? (frame % 45) / 45 : 0;
          return (
            <g key={i} opacity={appear}>
              {m.pulse ? (
                <circle cx={xy[0]} cy={xy[1]} r={(10 + 40 * pulse) * u} fill="none" stroke={color}
                  strokeWidth={2 * u} opacity={1 - pulse} />
              ) : null}
              <circle cx={xy[0]} cy={xy[1]} r={9 * u} fill={color} stroke={C.ocean} strokeWidth={3 * u} />
              {m.label ? (
                <text x={xy[0] + 18 * u} y={xy[1] + 10 * u} fill={paper ? '#2a2117' : colors.text} fontFamily={paper ? fonts.serif : fonts.sans}
                  fontWeight={paper ? 700 : 600} fontSize={(paper ? 44 : 30) * u} style={{paintOrder: 'stroke'}} stroke={C.ocean}
                  strokeWidth={6 * u}>
                  {m.label}
                </text>
              ) : null}
            </g>
          );
        })}
      </svg>
    </AbsoluteFill>
  );
};

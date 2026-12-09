import React, {useMemo} from 'react';
import {
  AbsoluteFill,
  Sequence,
  interpolate,
  useCurrentFrame,
  useVideoConfig,
  type CalculateMetadataFunction,
} from 'remotion';
import {buildShortTimeline, timelineDuration} from '../lib/timing';
import type {Scenario, ShortSpec} from '../schema/scenario';
import {SceneView} from '../scenes/SceneView';
import {colors, fonts, unitFor} from '../theme';
import {resolveProps, type ShortProps} from './props';

export const findShort = (scenario: Scenario, shortId: string | null): ShortSpec => {
  const short = shortId ? scenario.shorts.find((s) => s.id === shortId) : scenario.shorts[0];
  if (!short) throw new Error(shortId ? `"${shortId}" adlı short yok` : 'Senaryoda short tanımı yok');
  return short;
};

const SEGMENT_FADE = 6;

/** Kırpılan bölümler sert kesilmesin diye kısa geçiş. */
const SegmentFade: React.FC<{durationInFrames: number; children: React.ReactNode}> = ({durationInFrames, children}) => {
  const frame = useCurrentFrame();
  const o = interpolate(
    frame,
    [0, SEGMENT_FADE, durationInFrames - SEGMENT_FADE, durationInFrames],
    [0, 1, 1, 0],
    {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'},
  );
  return <AbsoluteFill style={{opacity: o}}>{children}</AbsoluteFill>;
};

const Hook: React.FC<{text: string}> = ({text}) => {
  const frame = useCurrentFrame();
  const {width, height} = useVideoConfig();
  const u = unitFor(width, height);
  // İlk 2,5 sn: ekranın ortasında büyük kanca, arka plan karartılır (Short akışında ilk saniye karar saniyesi)
  const o = interpolate(frame, [0, 4, 66, 78], [0, 1, 1, 0], {extrapolateRight: 'clamp'});
  return (
    <AbsoluteFill style={{justifyContent: 'center', alignItems: 'center', opacity: o, backgroundColor: 'rgba(0,0,0,0.45)'}}>
      <div
        style={{
          fontFamily: fonts.sans,
          fontWeight: 900,
          fontSize: 104 * u,
          lineHeight: 1.08,
          backgroundColor: colors.accent,
          padding: `${22 * u}px ${36 * u}px`,
          maxWidth: '88%',
          textAlign: 'center',
          marginTop: -260 * u,
          textTransform: 'uppercase',
        }}
      >
        <span style={{color: colors.background}}>{text}</span>
      </div>
    </AbsoluteFill>
  );
};

export const ShortVideo: React.FC<ShortProps> = ({scenario, audio, shortId}) => {
  const data = useMemo(() => {
    if (!scenario) return null;
    const short = findShort(scenario, shortId);
    return {short, timeline: buildShortTimeline(scenario, audio, short)};
  }, [scenario, audio, shortId]);
  if (!data) return null;
  const {short, timeline} = data;

  return (
    <AbsoluteFill style={{backgroundColor: colors.background}}>
      {timeline.map((item, i) => (
        <Sequence key={`${item.scene.id}-${i}`} from={item.from} durationInFrames={item.durationInFrames} name={item.scene.id}>
          <SegmentFade durationInFrames={item.durationInFrames}>
            {/* Sahneyi kırpma noktasından başlatmak için negatif ofset */}
            <Sequence from={-item.trimStartFrames} layout="none">
              <SceneView
                item={item}
                durationInFrames={item.sceneDurationInFrames}
                layout={short.layout}
                captionPosition={short.captionPosition}
                focus={item.focus}
                title={scenario?.title}
                brand={scenario?.brand}
                look={scenario?.look ? {...scenario.look, captions: 'on'} : undefined}
              />
            </Sequence>
          </SegmentFade>
        </Sequence>
      ))}
      {short.hook ? (
        <Sequence durationInFrames={75}>
          <Hook text={short.hook} />
        </Sequence>
      ) : null}
    </AbsoluteFill>
  );
};

export const calculateShortMetadata: CalculateMetadataFunction<ShortProps> = async ({props, abortSignal}) => {
  const resolved = await resolveProps(props, abortSignal);
  const short = findShort(resolved.scenario, resolved.shortId);
  return {
    durationInFrames: timelineDuration(buildShortTimeline(resolved.scenario, resolved.audio, short)),
    props: {...resolved, shortId: short.id},
  };
};

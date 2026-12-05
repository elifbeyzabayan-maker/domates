import React, {useMemo} from 'react';
import {AbsoluteFill, Sequence, interpolate, useCurrentFrame, type CalculateMetadataFunction} from 'remotion';
import {buildTimeline, timelineDuration} from '../lib/timing';
import {SceneView} from '../scenes/SceneView';
import {colors} from '../theme';
import {resolveProps, type VideoProps} from './props';

/** Sahneler arası çapraz geçiş (kare). Önceki sahne bu kadar uzar; yeni sahne üstünde belirir. Toplam süre değişmez. */
export const CROSSFADE_FRAMES = 12;

const FadeIn: React.FC<{enabled: boolean; children: React.ReactNode}> = ({enabled, children}) => {
  const frame = useCurrentFrame();
  const o = enabled ? interpolate(frame, [0, CROSSFADE_FRAMES], [0, 1], {extrapolateRight: 'clamp'}) : 1;
  return <AbsoluteFill style={{opacity: o}}>{children}</AbsoluteFill>;
};

export const MainVideo: React.FC<VideoProps> = ({scenario, audio}) => {
  const timeline = useMemo(() => (scenario ? buildTimeline(scenario, audio) : []), [scenario, audio]);
  return (
    <AbsoluteFill style={{backgroundColor: colors.background}}>
      {timeline.map((item, i) => {
        const last = i === timeline.length - 1;
        return (
          <Sequence
            key={item.scene.id}
            from={item.from}
            durationInFrames={item.durationInFrames + (last ? 0 : CROSSFADE_FRAMES)}
            name={item.scene.id}
          >
            <FadeIn enabled={i > 0 && scenario?.look?.transition !== 'cut'}>
              <SceneView item={item} durationInFrames={item.durationInFrames} layout="main" title={scenario?.title} brand={scenario?.brand} look={scenario?.look} />
            </FadeIn>
          </Sequence>
        );
      })}
    </AbsoluteFill>
  );
};

export const calculateMainMetadata: CalculateMetadataFunction<VideoProps> = async ({props, abortSignal}) => {
  const resolved = await resolveProps(props, abortSignal);
  return {
    durationInFrames: timelineDuration(buildTimeline(resolved.scenario, resolved.audio)),
    props: resolved,
  };
};

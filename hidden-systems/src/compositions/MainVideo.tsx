import React, {useMemo} from 'react';
import {AbsoluteFill, Sequence, type CalculateMetadataFunction} from 'remotion';
import {buildTimeline, timelineDuration} from '../lib/timing';
import {SceneView} from '../scenes/SceneView';
import {colors} from '../theme';
import {resolveProps, type VideoProps} from './props';

export const MainVideo: React.FC<VideoProps> = ({scenario, audio}) => {
  const timeline = useMemo(() => (scenario ? buildTimeline(scenario, audio) : []), [scenario, audio]);
  return (
    <AbsoluteFill style={{backgroundColor: colors.background}}>
      {timeline.map((item) => (
        <Sequence key={item.scene.id} from={item.from} durationInFrames={item.durationInFrames} name={item.scene.id}>
          <SceneView item={item} durationInFrames={item.durationInFrames} layout="main" title={scenario?.title} />
        </Sequence>
      ))}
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

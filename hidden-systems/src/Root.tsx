import React from 'react';
import {Composition} from 'remotion';
import {MainVideo, calculateMainMetadata} from './compositions/MainVideo';
import type {ShortProps, VideoProps} from './compositions/props';
import {ShortVideo, calculateShortMetadata} from './compositions/ShortVideo';
import {TestComposition} from './compositions/TestComposition';
import {FPS, MAIN_SIZE, SHORT_SIZE, TEST_DURATION_FRAMES} from './lib/timing';
import {loadFonts} from './theme/fonts';

loadFonts();

const emptyVideo: VideoProps = {scenario: null, audio: null};
const emptyShort: ShortProps = {scenario: null, audio: null, shortId: null};

export const RemotionRoot: React.FC = () => (
  <>
    <Composition
      id="Main"
      component={MainVideo}
      fps={FPS}
      {...MAIN_SIZE}
      durationInFrames={FPS * 10}
      defaultProps={emptyVideo}
      calculateMetadata={calculateMainMetadata}
    />
    <Composition
      id="Short"
      component={ShortVideo}
      fps={FPS}
      {...SHORT_SIZE}
      durationInFrames={FPS * 10}
      defaultProps={emptyShort}
      calculateMetadata={calculateShortMetadata}
    />
    <Composition id="Test" component={TestComposition} fps={FPS} {...MAIN_SIZE} durationInFrames={TEST_DURATION_FRAMES} />
  </>
);

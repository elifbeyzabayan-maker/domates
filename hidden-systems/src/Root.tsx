import React from 'react';
import {Composition, Still} from 'remotion';
import {MainVideo, calculateMainMetadata} from './compositions/MainVideo';
import type {ShortProps, VideoProps} from './compositions/props';
import {ShortVideo, calculateShortMetadata} from './compositions/ShortVideo';
import {TestComposition} from './compositions/TestComposition';
import {ChannelAvatar, ChannelBanner} from './compositions/ChannelArt';
import {Thumbnail, type ThumbnailProps} from './compositions/Thumbnail';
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
 <Still
      id="Thumbnail"
      component={Thumbnail}
      width={1280}
      height={720}
      defaultProps={{background: null, lines: ['THE SHIP', 'THAT *FROZE*', 'TRADE']} satisfies ThumbnailProps}
    />
    <Still id="ChannelBanner" component={ChannelBanner} width={2560} height={1440} />
    <Still id="ChannelAvatar" component={ChannelAvatar} width={800} height={800} />
    <Composition id="Test" component={TestComposition} fps={FPS} {...MAIN_SIZE} durationInFrames={TEST_DURATION_FRAMES} />
  </>
);

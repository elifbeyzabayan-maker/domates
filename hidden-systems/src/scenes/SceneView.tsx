import React, {useMemo} from 'react';
import {AbsoluteFill, Audio, interpolate, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import {Captions, type CaptionPosition} from '../components/Captions';
import {FilmOverlay} from '../components/FilmOverlay';
import {DustOverlay} from '../components/DustOverlay';
import {Visual} from '../components/Visual';
import {MAIN_CAPTION_CHARS, SHORT_CAPTION_CHARS, captionCues} from '../lib/captions';
import type {TimelineItem} from '../lib/timing';
import type {Focus} from '../schema/scenario';
import {FADE_FRAMES, colors} from '../theme';
import {LowerThird} from './LowerThird';
import {QuoteText} from './QuoteScene';
import {TitleText} from './TitleScene';

export type SceneLayout = 'main' | 'center-crop' | 'split' | 'text-focus';

/**
 * Tek bir sahneyi çizer. Sahne bileşenleri formattan bağımsızdır;
 * yatay ve dikey düzenler yalnızca `layout` ile ayrışır.
 */
export const SceneView: React.FC<{
  item: Pick<TimelineItem, 'scene' | 'audio' | 'speechSeconds'>;
  /** Sahnenin kendi tam süresi (kare) */
  durationInFrames: number;
  layout: SceneLayout;
  captionPosition?: CaptionPosition;
  focus?: Focus;
  title?: string;
  brand?: string;
  /** Ortak renk tonu ve geçiş (scenario.look) */
  look?: {grade?: 'none' | 'sepia' | 'cool'; transition?: 'dip' | 'cut'; captions?: 'on' | 'off'};
}> = ({item, durationInFrames, layout, captionPosition, focus, title, brand, look}) => {
  const {scene, audio, speechSeconds} = item;
  const frame = useCurrentFrame();
  const {height} = useVideoConfig();

  const cues = useMemo(
    () =>
      scene.narration && look?.captions !== 'off'
        ? captionCues(scene.narration, speechSeconds, layout === 'main' ? MAIN_CAPTION_CHARS : SHORT_CAPTION_CHARS, audio?.words)
        : [],
    [scene.narration, speechSeconds, layout, look?.captions, audio?.words],
  );

  const opacity = look?.transition === 'cut' ? 1 : interpolate(
    frame,
    [0, FADE_FRAMES, durationInFrames - FADE_FRAMES, durationInFrames],
    [0, 1, 1, 0],
    {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'},
  );

  const text = (() => {
    if (scene.type === 'title') return <TitleText title={scene.onScreenText ?? title ?? ''} kicker={brand} />;
    if (scene.type === 'quote' && scene.onScreenText)
      return <QuoteText text={scene.onScreenText} attribution={scene.attribution} />;
    if (scene.onScreenText && layout !== 'text-focus') return <LowerThird text={scene.onScreenText} />;
    return null;
  })();

  // Başlık/alıntı sahnelerinde metin öne çıksın diye arka plan daha çok karartılır
  const textDim = scene.type === 'title' || scene.type === 'quote' ? 0.78 : 0.2;

  let body: React.ReactNode;
  if (layout === 'split') {
    // Üst %56 görsel, alt kısım büyük altyazı
    body = (
      <AbsoluteFill style={{backgroundColor: colors.background}}>
        <AbsoluteFill style={{height: '56%', overflow: 'hidden'}}>
          <Visual visual={scene.visual} durationInFrames={durationInFrames} focus={focus} dim={textDim} />
          {text}
        </AbsoluteFill>
        <Captions cues={cues} position={captionPosition ?? 'bottom'} size="large" area={{top: '56%', bottom: '14%'}} />
      </AbsoluteFill>
    );
  } else if (layout === 'text-focus') {
    body = (
      <AbsoluteFill>
        <Visual visual={scene.visual} durationInFrames={durationInFrames} focus={focus} blur={height / 60} dim={0.6} />
        {text}
        <Captions cues={cues} position={captionPosition ?? 'bottom'} size="large" />
      </AbsoluteFill>
    );
  } else {
    body = (
      <AbsoluteFill>
        <Visual visual={scene.visual} durationInFrames={durationInFrames} focus={focus} dim={textDim} />
        {text}
        <Captions
          cues={cues}
          position={captionPosition ?? 'bottom'}
          size={layout === 'main' ? 'normal' : 'large'}
        />
      </AbsoluteFill>
    );
  }

  const grade = look?.grade === 'sepia'
    ? 'sepia(0.5) saturate(0.8) contrast(1.1) brightness(0.97)'
    : look?.grade === 'cool'
      ? 'saturate(0.7) hue-rotate(-8deg) contrast(1.1)'
      : undefined;
  return (
    <AbsoluteFill style={{opacity}}>
      <AbsoluteFill style={{filter: grade}}>{body}</AbsoluteFill>
      {scene.overlay === 'dust' ? <DustOverlay /> : null}
      <FilmOverlay />
      {audio ? <Audio src={staticFile(audio.file)} /> : null}
    </AbsoluteFill>
  );
};

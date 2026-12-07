import {MAIN_CAPTION_CHARS, SHORT_CAPTION_CHARS, captionCues, type Cue} from '../../src/lib/captions';
import {FPS, type ShortTimelineItem, type TimelineItem} from '../../src/lib/timing';

/** Kalite kontrol için: anlatımın videoda nerede olduğu (saniye). */
export type NarrationWindow = {sceneId: string; start: number; end: number; hasAudio: boolean};

export const mainCues = (timeline: TimelineItem[]): Cue[] =>
  timeline.flatMap((item) => {
    if (!item.scene.narration) return [];
    const offset = item.from / FPS;
    return captionCues(item.scene.narration, item.speechSeconds, MAIN_CAPTION_CHARS, item.audio?.words).map((c) => ({
      text: c.text,
      start: c.start + offset,
      end: c.end + offset,
    }));
  });

export const mainWindows = (timeline: TimelineItem[]): NarrationWindow[] =>
  timeline
    .filter((i) => i.scene.narration)
    .map((i) => ({sceneId: i.scene.id, start: i.from / FPS, end: i.from / FPS + i.speechSeconds, hasAudio: Boolean(i.audio)}));

export const shortCues = (timeline: ShortTimelineItem[]): Cue[] =>
  timeline.flatMap((item) => {
    if (!item.scene.narration) return [];
    const segStart = item.from / FPS;
    const segEnd = (item.from + item.durationInFrames) / FPS;
    const shift = segStart - item.trimStartFrames / FPS;
    return captionCues(item.scene.narration, item.speechSeconds, SHORT_CAPTION_CHARS, item.audio?.words)
      .map((c) => ({text: c.text, start: Math.max(segStart, c.start + shift), end: Math.min(segEnd, c.end + shift)}))
      .filter((c) => c.end - c.start > 0.05);
  });

export const shortWindows = (timeline: ShortTimelineItem[]): NarrationWindow[] =>
  timeline
    .filter((i) => i.scene.narration)
    .map((i) => {
      const segStart = i.from / FPS;
      const segEnd = (i.from + i.durationInFrames) / FPS;
      const speechEnd = segStart - i.trimStartFrames / FPS + i.speechSeconds;
      return {sceneId: i.scene.id, start: segStart, end: Math.max(segStart, Math.min(segEnd, speechEnd)), hasAudio: Boolean(i.audio)};
    })
    .filter((w) => w.end > w.start);

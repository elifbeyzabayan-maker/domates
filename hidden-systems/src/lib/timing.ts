import type {AudioEntry, AudioManifest} from '../schema/audio';
import type {Focus, Scenario, Scene, ShortSpec} from '../schema/scenario';

export const FPS = 30;
export const MAIN_SIZE = {width: 1920, height: 1080} as const;
export const SHORT_SIZE = {width: 1080, height: 1920} as const;
/** Shorts için YouTube üst sınırı (saniye). */
export const SHORT_MAX_SECONDS = 180;
/** Test kompozisyonu: 10 saniye. */
export const TEST_DURATION_FRAMES = 10 * FPS;

/** Ses bittikten sonra sahnenin nefes alması için eklenen süre. */
export const AUDIO_TAIL_SECONDS = 0.5;
/** Ne ses ne süre varsa: anlatım metninden tahmini süre (kelime/saniye). */
const FALLBACK_WORDS_PER_SECOND = 2.5;
const FALLBACK_MIN_SECONDS = 3;

export const secondsToFrames = (s: number) => Math.max(1, Math.round(s * FPS));

const wordCount = (text: string) => text.trim().split(/\s+/).filter(Boolean).length;

export type DurationSource = 'audio' | 'fixed' | 'estimate';

export const sceneDuration = (
  scene: Scene,
  audio: AudioEntry | undefined,
): {seconds: number; speechSeconds: number; source: DurationSource} => {
  if (audio) {
    const fixed = scene.durationInSeconds ?? 0;
    return {
      seconds: Math.max(audio.durationInSeconds + AUDIO_TAIL_SECONDS, fixed),
      speechSeconds: audio.durationInSeconds,
      source: 'audio',
    };
  }
  if (scene.durationInSeconds) {
    return {seconds: scene.durationInSeconds, speechSeconds: scene.durationInSeconds, source: 'fixed'};
  }
  const est = Math.max(FALLBACK_MIN_SECONDS, wordCount(scene.narration ?? '') / FALLBACK_WORDS_PER_SECOND);
  return {seconds: est, speechSeconds: est, source: 'estimate'};
};

export type TimelineItem = {
  scene: Scene;
  audio: AudioEntry | undefined;
  /** Kompozisyon içindeki başlangıç karesi */
  from: number;
  durationInFrames: number;
  speechSeconds: number;
  durationSource: DurationSource;
};

export const buildTimeline = (scenario: Scenario, audio: AudioManifest | null): TimelineItem[] => {
  let from = 0;
  return scenario.scenes.map((scene) => {
    const entry = scene.narration ? audio?.scenes[scene.id] : undefined;
    const d = sceneDuration(scene, entry);
    const item: TimelineItem = {
      scene,
      audio: entry,
      from,
      durationInFrames: secondsToFrames(d.seconds),
      speechSeconds: d.speechSeconds,
      durationSource: d.source,
    };
    from += item.durationInFrames;
    return item;
  });
};

export const timelineDuration = (items: {durationInFrames: number}[]) =>
  Math.max(1, items.reduce((sum, i) => sum + i.durationInFrames, 0));

export type ShortTimelineItem = TimelineItem & {
  /** Sahnenin kaç kare içeriden başlatılacağı */
  trimStartFrames: number;
  /** Sahnenin kendi tam süresi (kırpmadan önce) */
  sceneDurationInFrames: number;
  focus: Focus | undefined;
};

export const buildShortTimeline = (
  scenario: Scenario,
  audio: AudioManifest | null,
  short: ShortSpec,
): ShortTimelineItem[] => {
  const full = new Map(buildTimeline(scenario, audio).map((t) => [t.scene.id, t]));
  let from = 0;
  return short.segments.map((seg) => {
    const base = full.get(seg.sceneId);
    if (!base) throw new Error(`Short "${short.id}": "${seg.sceneId}" adlı sahne yok`);
    const trimStartFrames = Math.round((seg.trimStart ?? 0) * FPS);
    const trimEndFrames = Math.round((seg.trimEnd ?? 0) * FPS);
    const durationInFrames = base.durationInFrames - trimStartFrames - trimEndFrames;
    if (durationInFrames < FPS / 2) {
      throw new Error(`Short "${short.id}": "${seg.sceneId}" kırpma sonrası 0,5 saniyeden kısa`);
    }
    const focus = seg.focus ?? (base.scene.visual && 'focus' in base.scene.visual ? base.scene.visual.focus : undefined);
    const item: ShortTimelineItem = {
      ...base,
      from,
      durationInFrames,
      trimStartFrames,
      sceneDurationInFrames: base.durationInFrames,
      focus,
    };
    from += durationInFrames;
    return item;
  });
};

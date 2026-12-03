import {staticFile} from 'remotion';
import {audioManifestSchema, type AudioManifest} from '../schema/audio';
import {scenarioSchema, type Scenario} from '../schema/scenario';

/**
 * Render sırasında CLI senaryoyu ve ses manifestini doğrulanmış halde props olarak verir.
 * Studio'da props boşsa, public-dir olarak açılan proje klasöründen okunur.
 */
export type VideoProps = {
  scenario: Scenario | null;
  audio: AudioManifest | null;
};

export type ShortProps = VideoProps & {shortId: string | null};

const fetchJson = async (path: string, signal: AbortSignal | null): Promise<unknown | null> => {
  const res = await fetch(staticFile(path), {signal: signal ?? undefined});
  if (!res.ok) return null;
  return res.json();
};

export const resolveProps = async <P extends VideoProps>(props: P, signal: AbortSignal | null): Promise<P & {scenario: Scenario}> => {
  if (props.scenario) return props as P & {scenario: Scenario};
  const rawScenario = await fetchJson('scenario.json', signal);
  if (!rawScenario) {
    throw new Error('scenario.json bulunamadı. Studio\'yu bir proje klasörüyle açın: npm run hs -- studio <slug>');
  }
  const rawAudio = await fetchJson('audio/manifest.json', signal);
  return {
    ...props,
    scenario: scenarioSchema.parse(rawScenario),
    audio: rawAudio ? audioManifestSchema.parse(rawAudio) : null,
  };
};

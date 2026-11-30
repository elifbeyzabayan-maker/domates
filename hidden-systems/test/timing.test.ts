import assert from 'node:assert/strict';
import {test} from 'node:test';
import {AUDIO_TAIL_SECONDS, FPS, buildShortTimeline, buildTimeline, timelineDuration} from '../src/lib/timing';
import type {AudioManifest} from '../src/schema/audio';
import {scenarioSchema} from '../src/schema/scenario';

const scenario = scenarioSchema.parse({
  id: 't',
  title: 'T',
  scenes: [
    {id: 's1', type: 'title', durationInSeconds: 4},
    {id: 's2', type: 'narration', narration: 'Bir iki üç dört beş.'},
    {id: 's3', type: 'narration', narration: 'Altı yedi.', durationInSeconds: 2},
  ],
  shorts: [{id: 'k', title: 'K', layout: 'split', segments: [{sceneId: 's2', trimStart: 1}, {sceneId: 's3', trimEnd: 0.5}]}],
});
const audio: AudioManifest = {version: 1, scenes: {s2: {file: 'audio/s2.mp3', hash: 'x', durationInSeconds: 5, createdAt: ''}}};

test('ses varsa süre = ses + kuyruk; yoksa sabit süre', () => {
  const tl = buildTimeline(scenario, audio);
  assert.equal(tl[0].durationInFrames, 4 * FPS);
  assert.equal(tl[1].durationInFrames, Math.round((5 + AUDIO_TAIL_SECONDS) * FPS));
  assert.equal(tl[1].durationSource, 'audio');
  assert.equal(tl[2].durationInFrames, 2 * FPS);
  assert.equal(tl[1].from, tl[0].durationInFrames);
});

test('ses yoksa metinden tahmin (en az 3 sn)', () => {
  const tl = buildTimeline(scenario, null);
  assert.equal(tl[1].durationSource, 'estimate');
  assert.equal(tl[1].durationInFrames, 3 * FPS);
});

test('Shorts kırpma süreleri', () => {
  const st = buildShortTimeline(scenario, audio, scenario.shorts[0]);
  assert.equal(st[0].trimStartFrames, FPS);
  assert.equal(st[0].durationInFrames, Math.round(5.5 * FPS) - FPS);
  assert.equal(st[1].durationInFrames, Math.round(1.5 * FPS));
  assert.equal(st[1].from, st[0].durationInFrames);
  assert.equal(timelineDuration(st), st[0].durationInFrames + st[1].durationInFrames);
});

test('aşırı kırpma hata verir', () => {
  assert.throws(() =>
    buildShortTimeline(scenario, audio, {...scenario.shorts[0], segments: [{sceneId: 's3', trimStart: 1.8}]}),
  );
});

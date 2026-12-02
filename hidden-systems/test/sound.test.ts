import assert from 'node:assert/strict';
import {test} from 'node:test';
import type {Scene} from '../src/schema/scenario';
import {musicSource, parseIntegratedLufs, planSfx, sceneSfx, sfxSource} from '../cli/lib/sound';

const sc = (o: Partial<Scene>): Scene => ({id: 's', type: 'narration', ...o}) as Scene;

test('sceneSfx: otomatik ve açık efektler', () => {
  assert.equal(sceneSfx(sc({visual: {kind: 'stat', value: '1'}})), 'hit');
  assert.equal(sceneSfx(sc({visual: {kind: 'map'}})), 'whoosh');
  assert.equal(sceneSfx(sc({visual: {kind: 'image', src: 'a.jpg'}})), null);
  assert.equal(sceneSfx(sc({visual: {kind: 'image', src: 'a.jpg'}, sfx: 'wind'})), 'wind');
  assert.equal(sceneSfx(sc({visual: {kind: 'stat', value: '1'}, sfx: 'none'})), null);
});

test('planSfx: kısa efektler sabit süreli, rüzgâr sahne boyunca', () => {
  const ev = planSfx(
    [
      {scene: sc({visual: {kind: 'stat', value: '1'}}), from: 0, durationInFrames: 90},
      {scene: sc({visual: {kind: 'image', src: 'a.jpg'}}), from: 90, durationInFrames: 60},
      {scene: sc({visual: {kind: 'image', src: 'a.jpg'}, sfx: 'wind'}), from: 150, durationInFrames: 300},
    ],
    30,
  );
  assert.deepEqual(ev, [
    {type: 'hit', start: 0, duration: 1.4},
    {type: 'wind', start: 5, duration: 10},
  ]);
});

test('ses kaynakları süreyi içerir ve stereo çıkar', () => {
  for (const s of [musicSource('documentary', 12.5), musicSource('curious', 12.5), sfxSource('wind', 4), sfxSource('hit', 1.4)]) {
    assert.match(s, /pan=stereo/);
  }
  assert.match(musicSource('documentary', 12.5), /d=12\.50/);
});

test('parseIntegratedLufs: özet bölümünden okur', () => {
  const log = '[Parsed_ebur128_0] t: 1 M: -30 S: -30 I: -40.0 LUFS\n  Summary:\n  Integrated loudness:\n    I:         -22.6 LUFS\n';
  assert.equal(parseIntegratedLufs(log), -22.6);
  assert.equal(parseIntegratedLufs('nothing'), null);
});

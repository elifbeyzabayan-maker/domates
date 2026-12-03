import assert from 'node:assert/strict';
import {test} from 'node:test';
import {voiceHash, type VoiceSettings} from '../cli/lib/voice-hash';

const base: VoiceSettings = {provider: 'espeak', voiceId: 'tr+m3', model: 'espeak-ng-1.51', speed: 1};

test('aynı metin + ayar = aynı özet (boşluklar önemsiz)', () => {
  assert.equal(voiceHash('Merhaba dünya.', base), voiceHash('  Merhaba dünya. ', base));
});

test('metin, sağlayıcı, ses, model veya hız değişince özet değişir', () => {
  const h = voiceHash('Merhaba.', base);
  assert.notEqual(h, voiceHash('Merhaba!', base));
  assert.notEqual(h, voiceHash('Merhaba.', {...base, provider: 'fish-audio'}));
  assert.notEqual(h, voiceHash('Merhaba.', {...base, voiceId: 'tr+f3'}));
  assert.notEqual(h, voiceHash('Merhaba.', {...base, model: 'espeak-ng-1.52'}));
  assert.notEqual(h, voiceHash('Merhaba.', {...base, speed: 0.9}));
});

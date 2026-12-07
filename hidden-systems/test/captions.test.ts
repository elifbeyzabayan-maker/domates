import assert from 'node:assert/strict';
import {test} from 'node:test';
import {MAIN_CAPTION_CHARS, SHORT_CAPTION_CHARS, captionCues, splitCaptionText, toSrt} from '../src/lib/captions';

test('cümleleri ayırır ve sınırı aşmaz', () => {
  const text = 'Bu kanaldaki her video kod ile üretiliyor. Remotion, sahneleri React bileşenleri olarak tanımlamamızı sağlıyor.';
  for (const max of [MAIN_CAPTION_CHARS, SHORT_CAPTION_CHARS]) {
    const parts = splitCaptionText(text, max);
    assert.ok(parts.every((p) => p.length <= max), `${max}: ${JSON.stringify(parts)}`);
    assert.equal(parts.join(' '), text);
  }
});

test('sonda tek kelimelik parça bırakmaz', () => {
  const parts = splitCaptionText('Remotion, sahneleri React bileşenleri olarak tanımlamamızı sağlıyor.', SHORT_CAPTION_CHARS);
  assert.ok(parts.every((p) => p.split(' ').length > 1), JSON.stringify(parts));
});

test('zamanlama konuşma süresini tam kaplar ve sıralıdır', () => {
  const cues = captionCues('Birinci cümle. İkinci cümle biraz daha uzun.', 6, MAIN_CAPTION_CHARS);
  assert.equal(cues[0].start, 0);
  assert.ok(Math.abs(cues.at(-1)!.end - 6) < 1e-9);
  for (let i = 1; i < cues.length; i++) assert.equal(cues[i].start, cues[i - 1].end);
});

test('SRT biçimi', () => {
  assert.equal(toSrt([{text: 'Merhaba', start: 1.5, end: 62.25}]), '1\n00:00:01,500 --> 00:01:02,250\nMerhaba\n');
});

test('kelime zamanları varsa altyazı parçaları gerçek zamanlara oturur', () => {
  const text = 'Birinci cümle burada. İkinci cümle geliyor.';
  const words = [
    {w: 'Birinci', s: 0.1, e: 0.5},
    {w: 'cümle', s: 0.6, e: 0.9},
    {w: 'burada.', s: 1.0, e: 1.4},
    {w: 'İkinci', s: 2.5, e: 2.9},
    {w: 'cümle', s: 3.0, e: 3.3},
    {w: 'geliyor.', s: 3.4, e: 3.9},
  ];
  const cues = captionCues(text, 4, MAIN_CAPTION_CHARS, words);
  assert.equal(cues.length, 2);
  assert.equal(cues[1].start, 2.5);
  // ilk parçadan sonra uzun boşluk var: kısa süre sonra kapanır, ikinci parçanın başına uzanmaz
  assert.ok(cues[0].end < 2.0);
});

test('kelime sayısı uyuşmazsa orantılı dağıtıma döner', () => {
  const cues = captionCues('Bir iki üç.', 3, MAIN_CAPTION_CHARS, [{w: 'Bir', s: 0, e: 1}]);
  assert.equal(cues.length, 1);
  assert.equal(cues[0].start, 0);
  assert.equal(cues[0].end, 3);
});

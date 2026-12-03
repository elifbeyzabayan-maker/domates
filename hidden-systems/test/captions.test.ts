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

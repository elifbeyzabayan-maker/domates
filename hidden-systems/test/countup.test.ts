import assert from 'node:assert/strict';
import {test} from 'node:test';
import {formatCountable, parseCountable} from '../src/lib/countup';

test('parseCountable: sayılabilen değerler', () => {
  assert.deepEqual(parseCountable('$787,637'), {prefix: '$', target: 787637, decimals: 0, commas: true, suffix: ''});
  assert.deepEqual(parseCountable('2.5M'), {prefix: '', target: 2.5, decimals: 1, commas: false, suffix: 'M'});
  assert.equal(parseCountable('~3,000')?.prefix, '~');
  assert.equal(parseCountable('+69%')?.suffix, '%');
});

test('parseCountable: yıllar, tarihler ve metin sayılmaz', () => {
  assert.equal(parseCountable('1928'), null);
  assert.equal(parseCountable('APR 27'), null);
  assert.equal(parseCountable('DUST BOWL'), null);
  assert.equal(parseCountable('0'), null);
});

test('formatCountable: ilerlemeye göre biçim korunur', () => {
  const c = parseCountable('$787,637')!;
  assert.equal(formatCountable(c, 1), '$787,637');
  assert.equal(formatCountable(c, 0.5), '$393,819');
  assert.equal(formatCountable(parseCountable('2.5M')!, 0.5), '1.3M');
  assert.equal(formatCountable(parseCountable('300 mi')!, 1), '300 mi');
});

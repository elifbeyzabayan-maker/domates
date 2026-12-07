import assert from 'node:assert/strict';
import {test} from 'node:test';
import {groupScenes, splitByScenes} from '../cli/lib/chapters';

test('sahneler karakter sınırına göre gruplanır, sahne bölünmez', () => {
  const g = groupScenes([{narration: 'a'.repeat(50)}, {narration: 'b'.repeat(50)}, {narration: 'c'.repeat(50)}], 110);
  assert.deepEqual(g.map((x) => x.length), [2, 1]);
});

test('grup sesi kelimelerden sahnelere bölünür', () => {
  const words = [
    {w: 'Bir', s: 0, e: 0.3},
    {w: 'iki.', s: 0.4, e: 0.8},
    {w: 'Üç', s: 1.5, e: 1.8},
    {w: 'dört.', s: 1.9, e: 2.3},
  ];
  const r = splitByScenes(['Bir iki.', 'Üç dört.'], words, 3)!;
  assert.equal(r.length, 2);
  assert.equal(r[0].start, 0);
  assert.ok(Math.abs(r[0].end - 1.42) < 1e-9);
  assert.equal(r[1].end, 3);
  assert.ok(Math.abs(r[1].words[0].s - 0.08) < 1e-9);
  assert.equal(splitByScenes(['Bir iki üç.'], words.slice(0, 2), 1), null);
});

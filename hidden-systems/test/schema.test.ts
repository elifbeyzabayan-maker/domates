import assert from 'node:assert/strict';
import {test} from 'node:test';
import {visualSrcs} from '../src/schema/scenario';

test('visualSrcs: ana görsel + ek görseller + rakam kartı arka planı', () => {
  assert.deepEqual(visualSrcs({kind: 'image', src: 'a.jpg', more: ['b.jpg', 'c.jpg']}), ['a.jpg', 'b.jpg', 'c.jpg']);
  assert.deepEqual(visualSrcs({kind: 'image', src: 'a.jpg'}), ['a.jpg']);
  assert.deepEqual(visualSrcs({kind: 'stat', value: '1', background: 'bg.jpg'}), ['bg.jpg']);
  assert.deepEqual(visualSrcs({kind: 'stat', value: '1'}), []);
  assert.deepEqual(visualSrcs({kind: 'color'}), []);
  assert.deepEqual(visualSrcs(undefined), []);
});

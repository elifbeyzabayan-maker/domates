import {mkdirSync} from 'node:fs';
import {join} from 'node:path';
import {FPS, MAIN_SIZE, TEST_DURATION_FRAMES} from '../../src/lib/timing';
import {log} from '../lib/log';
import {printQc, runQc} from '../lib/qc';
import {render} from '../lib/renderer';
import {OUT_DIR} from '../lib/paths';

/** render-test — 10 saniyelik Test kompozisyonunu render edip kalite kontrolünden geçirir. */
export const renderTest = async () => {
  const dir = join(OUT_DIR, '_test');
  // Test kompozisyonu dış dosya kullanmaz; boş bir public klasörü yeterli.
  const publicDir = join(dir, 'public');
  mkdirSync(publicDir, {recursive: true});
  const output = join(dir, 'test.mp4');
  log.step(`Render: Test → ${output}`);
  await render({compositionId: 'Test', inputProps: {}, output, inputFiles: [], publicDir});
  const report = runQc(
    output,
    {...MAIN_SIZE, fps: FPS, durationInSeconds: TEST_DURATION_FRAMES / FPS, narration: [], draft: true},
    join(dir, 'qc-test.json'),
  );
  printQc(report);
  return report.status !== 'fail';
};

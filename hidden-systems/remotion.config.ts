// Remotion Studio ve `npx remotion` komutları için ayarlar.
// Programatik render (cli/commands/render.ts) bu dosyayı okumaz; ayarlar orada ayrıca verilir.
import {Config} from '@remotion/cli/config';

Config.setVideoImageFormat('jpeg');
Config.setOverwriteOutput(true);

import assert from 'node:assert/strict';
import {test} from 'node:test';
import {mapLicense, mapPage, stripHtml} from '../cli/lib/sources/commons';
import {describeFromUrl, mapPhoto, pickVideoFile} from '../cli/lib/sources/pexels';

test('Commons lisans eşleştirme: ticari kullanıma uygun olanlar', () => {
  assert.equal(mapLicense('cc0', 'CC0'), 'CC0');
  assert.equal(mapLicense('pd', 'Public domain'), 'public-domain');
  assert.equal(mapLicense('pd-usgov-nasa', 'Public domain'), 'public-domain');
  assert.equal(mapLicense('cc-by-4.0', 'CC BY 4.0'), 'CC-BY-4.0');
  assert.equal(mapLicense('cc-by-sa-3.0', 'CC BY-SA 3.0'), 'CC-BY-SA-3.0');
  assert.equal(mapLicense('cc-by-2.0', 'CC BY 2.0'), 'CC-BY-2.0');
});

test('Commons lisans eşleştirme: NC/ND/bilinmeyen elenir', () => {
  assert.equal(mapLicense('cc-by-nc-4.0', 'CC BY-NC 4.0'), null);
  assert.equal(mapLicense('cc-by-nd-4.0', 'CC BY-ND 4.0'), null);
  assert.equal(mapLicense('cc-by-nc-sa-2.0', 'CC BY-NC-SA 2.0'), null);
  assert.equal(mapLicense('gfdl', 'GFDL'), null);
  assert.equal(mapLicense(undefined, undefined), null);
  assert.equal(mapLicense('cc-by-1.0', 'CC BY 1.0'), null);
});

test('HTML temizleme', () => {
  assert.equal(stripHtml('<a href="x">NASA</a> &amp; <b>ESA</b>'), 'NASA & ESA');
});

const page = (mime: string, license: string, width = 4000) => ({
  pageid: 42,
  title: 'File:Map of cables.svg',
  imageinfo: [
    {
      url: 'https://upload.wikimedia.org/a/Map.svg',
      thumburl: 'https://upload.wikimedia.org/thumb/a/Map.svg/3840px-Map.svg.png',
      thumbwidth: 3840,
      thumbheight: 2160,
      width,
      height: 2250,
      mime,
      descriptionurl: 'https://commons.wikimedia.org/wiki/File:Map.svg',
      extmetadata: {
        License: {value: license},
        LicenseShortName: {value: 'CC BY-SA 4.0'},
        Artist: {value: '<a href="u">Jane Doe</a>'},
        ImageDescription: {value: 'Map of <i>submarine</i> cables'},
      },
    },
  ],
});

test('Commons: SVG harita raster küçük resim olarak indirilir, atıf hazırlanır', () => {
  const c = mapPage(page('image/svg+xml', 'cc-by-sa-4.0'))!;
  assert.equal(c.downloadUrl.endsWith('.png'), true);
  assert.equal(c.ext, 'png');
  assert.equal(c.width, 3840);
  assert.equal(c.license, 'CC-BY-SA-4.0');
  assert.equal(c.author, 'Jane Doe');
  assert.equal(c.attribution, 'Jane Doe / Wikimedia Commons / CC BY-SA 4.0');
  assert.equal(c.description, 'Map of submarine cables');
});

test('Commons: lisansı uygun olmayan dosya aday olmaz', () => {
  assert.equal(mapPage(page('image/jpeg', 'cc-by-nc-4.0')), null);
});

test('Pexels: video dosyası seçimi (1920 ve üstünün en küçüğü)', () => {
  const f = pickVideoFile([
    {quality: 'sd', file_type: 'video/mp4', width: 960, height: 540, link: 'sd'},
    {quality: 'uhd', file_type: 'video/mp4', width: 3840, height: 2160, link: 'uhd'},
    {quality: 'hd', file_type: 'video/mp4', width: 1920, height: 1080, link: 'hd'},
  ]);
  assert.equal(f.link, 'hd');
});

test('Pexels: fotoğraf eşleme ve açıklama', () => {
  assert.equal(describeFromUrl('https://www.pexels.com/video/cargo-ship-at-sea-1234567/'), 'cargo ship at sea');
  const c = mapPhoto({
    id: 7,
    width: 6000,
    height: 4000,
    url: 'https://www.pexels.com/photo/port-cranes-7/',
    photographer: 'Ali',
    photographer_url: 'https://www.pexels.com/@ali',
    alt: '',
    src: {original: 'orig.jpg', large2x: 'large2x.jpg'},
  });
  assert.equal(c.downloadUrl, 'large2x.jpg');
  assert.equal(c.license, 'Pexels');
  assert.equal(c.description, 'port cranes');
});

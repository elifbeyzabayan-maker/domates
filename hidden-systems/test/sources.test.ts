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

import {iiifDownloadUrl, iiifFullSize, largestStorageJpg, mapLocResult, isLocRightsOk} from '../cli/lib/sources/loc';
import {mapNasaItem, pickNasaImage} from '../cli/lib/sources/nasa';

test('NASA: orijinal makul boyuttaysa onu, çok büyükse en büyük alternatifi seçer', () => {
  const links = [
    {href: 'a~orig.jpg', rel: 'canonical', render: 'image', width: 9000, height: 6000},
    {href: 'a~large.jpg', rel: 'alternate', render: 'image', width: 1920, height: 1280},
    {href: 'a~medium.jpg', rel: 'alternate', render: 'image', width: 1280, height: 853},
  ];
  assert.equal(pickNasaImage(links)!.href, 'a~large.jpg');
  assert.equal(pickNasaImage([{...links[0], width: 5000}])!.href, 'a~orig.jpg');
});

test('NASA: telif bildirimi olan öğe elenir; diğerleri kamu malı + kısıtlama notu', () => {
  const item = (description: string) => ({
    href: 'x',
    data: [{nasa_id: 'iss1', title: 'Suez', description, center: 'JSC', media_type: 'image'}],
    links: [{href: 'iss1~orig.jpg', rel: 'canonical', render: 'image', width: 3000, height: 2000}],
  });
  assert.equal(mapNasaItem(item('Photo © Someone')), null);
  const c = mapNasaItem(item('Suez Canal from the ISS'))!;
  assert.equal(c.license, 'public-domain');
  assert.equal(c.pageUrl, 'https://images.nasa.gov/details/iss1');
  assert.ok(c.restrictions?.includes('NASA'));
});

test('LoC: IIIF tam boyut ve 3840 kutu adresi', () => {
  const u = 'https://tile.loc.gov/image-services/iiif/service:pnp:highsm:12068/full/pct:50/0/default.jpg#h=2204&w=1734';
  assert.deepEqual(iiifFullSize(u), {width: 3468, height: 4408});
  assert.equal(iiifDownloadUrl(u), 'https://tile.loc.gov/image-services/iiif/service:pnp:highsm:12068/full/!3840,3840/0/default.jpg');
});

test('LoC: IIIF yoksa en büyük düz jpg; erişimi kısıtlı öğe elenir; hak doğrulaması zorunlu', () => {
  const urls = [
    'https://tile.loc.gov/storage-services/service/pnp/x/1_150px.jpg#h=80&w=150',
    'https://tile.loc.gov/storage-services/service/pnp/x/1r.jpg#h=340&w=640',
    'https://tile.loc.gov/storage-services/service/pnp/x/1v.jpg#h=544&w=1024',
  ];
  assert.equal(largestStorageJpg(urls)!.width, 1024);
  const r = {id: 'i', url: 'https://www.loc.gov/item/123/', title: 'Switchboard', image_url: urls};
  assert.equal(mapLocResult({...r, access_restricted: true}), null);
  const c = mapLocResult(r)!;
  assert.equal(c.downloadUrl, 'https://tile.loc.gov/storage-services/service/pnp/x/1v.jpg');
  assert.equal(c.verifyRightsAt, 'https://www.loc.gov/item/123/?fo=json');
});

test('LoC hak metni: yalnızca açıkça kısıtlamasız ifadeler kabul edilir', () => {
  assert.ok(isLocRightsOk('No known restrictions on publication.'));
  assert.ok(isLocRightsOk('<p>The contents of the Library of Congress Farm Security Administration/Office of War Information Black-and-White Negatives are in the public domain and are free to use and reuse.</p>'));
  assert.ok(isLocRightsOk('<p>The Library of Congress is unaware of any copyright or other restrictions in the World Digital Library Collection. Absent any such restrictions, these materials are free to use and reuse.</p>'));
  assert.ok(!isLocRightsOk('Rights status not evaluated.'));
  assert.ok(!isLocRightsOk('Publication may be restricted. For information see "New York World-Telegram & the Sun..."'));
  assert.ok(!isLocRightsOk('This item may be in the public domain; rights status not determined.'));
});

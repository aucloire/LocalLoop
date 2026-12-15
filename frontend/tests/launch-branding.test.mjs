import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { accentGeometry, launchGeometry } from '../src/ui/launchGeometry.ts';

const root = new URL('../', import.meta.url);
const read = path => readFileSync(new URL(path, root));
const config = JSON.parse(read('app.json').toString('utf8')).expo;

test('native launch uses the original LocalLoop icon and Figma cream', () => {
  assert.equal(config.icon, './assets/brand/app-icon.png');
  const plugin = config.plugins.find(entry => Array.isArray(entry) && entry[0] === 'expo-splash-screen');
  assert.ok(plugin);
  assert.deepEqual(plugin[1], { backgroundColor: '#FFFBF3', image: './assets/brand/app-icon.png', imageWidth: 126, resizeMode: 'contain' });
  assert.equal(config.android.package, 'fun.stei.localloop');
});

test('launch lockup matches Figma reference coordinates', () => {
  assert.deepEqual(launchGeometry(390, 844), { scale: 1, accentScale: 1, lockupLeft: 32, lockupTop: 208 });
});

test('lockup remains centered without stretching on different portrait sizes', () => {
  for (const [width, height] of [[360, 800], [393, 873], [390, 700], [480, 920]]) {
    const g = launchGeometry(width, height);
    assert.ok(g.lockupLeft >= 0 && g.lockupTop >= 0);
    assert.ok(g.lockupLeft + 326 * g.scale <= width);
    assert.ok(g.lockupTop + 404 * g.scale <= height);
    assert.ok(Math.abs(g.lockupLeft - (width - 326 * g.scale) / 2) < 1e-9);
    assert.ok(2 * 164 * g.accentScale < height);
  }
});

test('corner accents support the original clipped or rotated Figma exports', () => {
  assert.deepEqual(accentGeometry(1170, 2532), { left: 0, top: 0, width: 390, height: 844, rotation: 0 });
  assert.equal(accentGeometry(1883, 3393).left, -144);
  assert.equal(accentGeometry(1530, 3243).rotation, 6.418168);
});

function pngSize(file) {
  const bytes = read(`assets/brand/${file}`);
  assert.ok(bytes.length > 24, `${file} is empty or truncated`);
  assert.equal(bytes.subarray(0, 8).toString('hex'), '89504e470d0a1a0a', `${file} must be PNG`);
  assert.equal(bytes.toString('ascii', 12, 16), 'IHDR');
  return [bytes.readUInt32BE(16), bytes.readUInt32BE(20)];
}

test('all five original brand exports exist with their expected proportions', () => {
  const [iw, ih] = pngSize('app-icon.png');
  assert.equal(iw, ih, 'App icon must be square');
  assert.ok(iw >= 1024, 'Export the app icon at 1024 px or larger');
  for (const [file, w, h] of [['primary-logo.png', 254, 64], ['brand-mark.png', 96, 96], ['launch-illustration.png', 326, 304]]) {
    const [aw, ah] = pngSize(file);
    assert.ok(aw >= w && ah >= h && Math.abs(aw / ah - w / h) < 0.01, `${file} has the wrong export bounds`);
  }
  const [aw, ah] = pngSize('launch-accents.png');
  const geometry = accentGeometry(aw, ah);
  assert.ok(aw >= geometry.width - 1 && ah >= geometry.height - 1 && Math.abs(aw / ah - geometry.width / geometry.height) < 0.004,
    'Export launch-accents.png from the original Group 1 layer without manual cropping');
});

import assert from 'node:assert/strict';
import test from 'node:test';
import { posterGeometry, draggedPosterCrop } from '../src/ui/posterGeometry.ts';

const frame = { width: 170, height: 95 };
const portrait = { width: 400, height: 600 };
const centered = { focus_x: 0.5, focus_y: 0.5, zoom: 1 };

test('cover at 1x crops a portrait and allows panning to its top edge', () => {
  const layout = posterGeometry(frame, portrait, centered, 'cover');
  assert.equal(layout.overflowX, 0);
  assert.ok(layout.overflowY > 0);
  const top = draggedPosterCrop(frame, portrait, centered, 0, layout.overflowY / 2);
  assert.equal(top.focus_y, 0);
  assert.ok(Math.abs(posterGeometry(frame, portrait, top, 'cover').top) < 0.001);
});

test('wide image at 1x pans horizontally and clamps to its edges', () => {
  const wide = { width: 1200, height: 200 };
  const layout = posterGeometry(frame, wide, centered, 'cover');
  assert.ok(layout.overflowX > 0);
  assert.equal(layout.overflowY, 0);
  const right = draggedPosterCrop(frame, wide, centered, -1000, 500);
  assert.equal(right.focus_x, 1);
  assert.equal(right.focus_y, 0.5);
});

test('image matching the preview at 1x cannot pan, but can zoom then pan', () => {
  const matching = { width: 340, height: 190 };
  assert.deepEqual(draggedPosterCrop(frame, matching, centered, 100, 100), centered);
  const zoomed = { ...centered, zoom: 1.5 };
  assert.ok(posterGeometry(frame, matching, zoomed, 'cover').overflowY > 0);
  assert.notEqual(draggedPosterCrop(frame, matching, zoomed, 0, 10).focus_y, 0.5);
});

test('contain mode centers the full image without cropping', () => {
  const layout = posterGeometry(frame, portrait, { ...centered, zoom: 2 }, 'contain');
  assert.equal(layout.overflowX, 0);
  assert.equal(layout.overflowY, 0);
  assert.ok(layout.left > 0);
});

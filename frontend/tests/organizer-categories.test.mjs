import test from 'node:test';
import assert from 'node:assert/strict';
import { eventCategories, isEventCategory } from '../src/organizer/categories.ts';

test('organizer categories include existing participant discovery categories', () => {
  for (const category of ['Workshop', 'Sports', 'Community', 'Music', 'Outdoors', 'Social']) {
    assert.equal(isEventCategory(category), true);
  }
});

test('organizer categories are unique and leave room for custom legacy values', () => {
  assert.equal(new Set(eventCategories).size, eventCategories.length);
  assert.ok(eventCategories.every(category => category.length <= 64));
  assert.equal(isEventCategory('Traditional Dance'), false);
});

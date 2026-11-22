import test from 'node:test';
import assert from 'node:assert/strict';
import { canCheckIn } from '../src/organizer/rosterRules.ts';

test('only published events with unchecked confirmed registrations can check in', () => {
  assert.equal(canCheckIn({ status: 'confirmed', checked_in_at: null }, 'published'), true);
  assert.equal(canCheckIn({ status: 'waitlisted', checked_in_at: null }, 'published'), false);
  assert.equal(canCheckIn({ status: 'cancelled', checked_in_at: null }, 'published'), false);
  assert.equal(canCheckIn({ status: 'confirmed', checked_in_at: '2026-11-22T07:00:00Z' }, 'published'), false);
  assert.equal(canCheckIn({ status: 'confirmed', checked_in_at: null }, 'draft'), false);
  assert.equal(canCheckIn({ status: 'confirmed', checked_in_at: null }, 'cancelled'), false);
});

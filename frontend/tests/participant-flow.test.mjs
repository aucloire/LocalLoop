import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, existsSync } from 'node:fs';
import { eventQuery, registrationTab, formatEventDate, eventTime } from '../src/participant/api.ts';

const base = new URL('../', import.meta.url);
const source = (file) => readFileSync(new URL(file, base), 'utf8');

test('search and category filters use actual /api/events query fields', () => {
  const result = eventQuery({ q: '  tennis  ', category: 'Sports', location: 'bandung' });
  const url = new URL(result, 'https://api.example.test');
  assert.equal(url.pathname, '/api/events');
  assert.equal(url.searchParams.get('q'), 'tennis');
  assert.equal(url.searchParams.get('category'), 'Sports');
  assert.equal(url.searchParams.get('location'), 'Bandung');
});
test('date filter uses supported UTC starts_from and starts_before', () => {
  const query = eventQuery({ date: 'week' }, new Date('2026-11-22T10:00:00Z'));
  const parsed = new URL(query, 'https://example.test');
  assert.equal(parsed.searchParams.get('starts_from'), '2026-11-22T10:00:00.000Z');
  assert.equal(parsed.searchParams.get('starts_before'), '2026-11-29T10:00:00.000Z');
});
test('published catalog does not assume fabricated seat-count fields', () => {
  const src = source('src/participant/EventDetailScreen.tsx');
  assert.match(src, /Capacity: \{event\.capacity\} spots/);
  assert.doesNotMatch(src, /spots filled|confirmed_count|filled_seats/);
});
test('registration sends true waitlist preference and never invents question IDs', () => {
  const src = source('src/participant/api.ts');
  assert.match(src, /join_waitlist: true/);
  assert.match(src, /interest_answers: \[\]/);
});
test('all standard back screens reuse existing Screen Header Back, not Soft Pop', () => {
  const reusable = source('src/participant/Components.tsx');
  assert.match(reusable, /<BrandHeader title=\{title\} subtitle=\{subtitle\} onBack=/);
  for (const file of ['RegistrationScreen', 'RegistrationResultScreen', 'ParticipationScreen', 'ReconfirmationScreen','NotificationsScreen']) {
    assert.match(source(`src/participant/${file}.tsx`), /<ScreenHeaderBack/);
  }
  assert.doesNotMatch(reusable, /SoftPopScreenHeader|SoftPopHeaderBack/);
});
test('every participant tab has a real route guarded in the stack', () => {
  const layout = source('app/_layout.tsx');
  for (const page of ['participant-home', 'explore', 'my-events', 'participant-profile', 'event/[id]', 'registration/[id]', 'participation/[id]']) {
    assert.ok(existsSync(new URL(`app/${page}.tsx`, base)));
    assert.ok(layout.includes(`name="${page}"`));
  }
});
test('registration status classification follows backend status and time', () => {
  const sample = { status: 'confirmed', event_status: 'published', event_starts_at: '2026-11-28T10:00:00Z', event_ends_at: '2026-11-28T12:00:00Z' };
  assert.equal(registrationTab(sample, new Date('2026-11-22T10:00:00Z')), 'Upcoming');
  assert.equal(registrationTab({ ...sample, status: 'waitlisted' }, new Date('2026-11-22T10:00:00Z')), 'Waitlist');
  assert.equal(registrationTab(sample, new Date('2026-12-01T10:00:00Z')), 'Past');
  assert.equal(registrationTab({ ...sample, status: 'waitlisted', event_status: 'cancelled' }), 'Past');
});
test('event time is rendered in WIB without fake schedules', () => {
  assert.equal(formatEventDate(null), 'Date to be announced');
  assert.equal(eventTime(null), 'Time to be announced');
  assert.match(eventTime('2026-11-28T02:00:00Z'), /09:00 WIB/);
});

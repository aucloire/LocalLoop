import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, existsSync } from 'node:fs';
import { eventQuery, registrationTab, formatEventDate, eventTime, registrationPayload, fetchInterestQuestions, createRegistration} from '../src/participant/api.ts';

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
const questions = [
  { id: 11, event_id: 7, prompt: 'Topic?', options: ['Art', 'Music'] },
  { id: 12, event_id: 7, prompt: 'Experience?', options: ['New', 'Experienced'] },
  { id: 13, event_id: 8, prompt: 'Other event?', options: ['Yes', 'No'] },
];
test('registration sends only real, consented answers from the current event', () => {
  assert.deepEqual(registrationPayload(7, questions, { 11: 'Art', 12: 'Invalid', 13: 'Yes', 999: 'Fake' }, true), {
    join_waitlist: true, interest_consent: true, interest_answers: [{ question_id: 11, answer: 'Art' }],
  });
  assert.deepEqual(registrationPayload(7, questions, { 11: 'Art' }, false), {
    join_waitlist: true, interest_consent: false, interest_answers: [],
  });
  assert.deepEqual(registrationPayload(7, questions, {}, true), {
    join_waitlist: true, interest_consent: false, interest_answers: [],
  });
});
test('registration limits answers to one per question and at most three', () => {
  const many = [11, 11, 12, 13, 14].map(id => ({ id, event_id: 7, prompt: 'Topic?', options: ['Art', 'Music'] }));
  const payload = registrationPayload(7, many, { 11: 'Art', 12: 'Music', 13: 'Art', 14: 'Music' }, true);
  assert.deepEqual(payload.interest_answers.map(answer => answer.question_id), [11, 12, 13]);
});
test('question retrieval and registration use real API contracts', async t => {
  const previous = process.env.EXPO_PUBLIC_API_URL;
  process.env.EXPO_PUBLIC_API_URL = 'https://api.example.test';
  t.after(() => { if (previous === undefined) delete process.env.EXPO_PUBLIC_API_URL; else process.env.EXPO_PUBLIC_API_URL = previous; });
  const mock = t.mock.method(globalThis, 'fetch', async (url, init) => {
    if (init.method === 'GET') return Response.json({ items: questions.slice(0, 2) });
    return Response.json({ id: 4, event_id: 7, status: 'confirmed' });
  });
  const result = await fetchInterestQuestions(7);
  assert.equal(mock.mock.calls[0].arguments[0], 'https://api.example.test/api/events/7/interest-questions');
  await createRegistration(7, 'token', true, result.items, { 11: 'Music', 12: 'New' });
  const [url, init] = mock.mock.calls[1].arguments;
  assert.equal(url, 'https://api.example.test/api/events/7/registrations');
  assert.equal(init.headers.Authorization, 'Bearer token');
  assert.deepEqual(JSON.parse(init.body), { join_waitlist: true, interest_consent: true, interest_answers: [
    { question_id: 11, answer: 'Music' }, { question_id: 12, answer: 'New' },
  ] });
  mock.mock.mockImplementation(async () => Response.json({ items: [questions[2]] }));
  await assert.rejects(fetchInterestQuestions(7), /Invalid interest questions response/);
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

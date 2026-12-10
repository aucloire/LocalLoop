import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { canCancelPublishedEvent, validCancellationReason, emptyForm, formFromEvent, toEventPayload, toWibIso, validateForm, validateInterestQuestion, localDay, localTime} from '../src/organizer/eventForm.ts';

test('organizer cancellation is limited to upcoming published events', () => {
  const now = Date.parse('2026-12-10T00:00:00Z');
  const future = { status: 'published', starts_at: '2026-12-12T02:00:00Z' };
  assert.equal(canCancelPublishedEvent(future, now), true);
  for (const status of ['draft', 'cancelled']) assert.equal(canCancelPublishedEvent({ ...future, status }, now), false);
  for (const starts_at of [null, 'invalid', '2026-12-09T02:00:00Z', '2026-12-10T00:00:00Z']) {
    assert.equal(canCancelPublishedEvent({ ...future, starts_at }, now), false);
  }
});
test('organizer cancellation requires a nonblank reason of at most 500 characters', () => {
  assert.equal(validCancellationReason('   '), false);
  assert.equal(validCancellationReason(' Venue unavailable '), true);
  assert.equal(validCancellationReason('x'.repeat(500)), true);
  assert.equal(validCancellationReason('x'.repeat(501)), false);
});
test('organizer cancellation uses the existing guarded POST contract and explicit confirmation', () => {
  const api = readFileSync(new URL('../src/organizer/api.ts', import.meta.url), 'utf8');
  const screen = readFileSync(new URL('../src/organizer/EventOverviewScreen.tsx', import.meta.url), 'utf8');
  assert.ok(api.includes('`/api/events/${id}/cancel`'));
  assert.ok(api.includes("token, method: 'POST', body: { reason: reason.trim() }"));
  assert.ok(api.includes("result.status !== 'cancelled'"));
  assert.ok(screen.includes("Alert.alert('Cancel this event?'"));
  assert.ok(screen.includes("style: 'destructive'"));
  assert.ok(screen.includes('if (!active.current || submitting.current || !token || !validCancellationReason(reason)) return;'));
  assert.ok(screen.includes('await cancelOrganizerEvent(event.id, reason, token)'));
  assert.ok(screen.includes('canCancelPublishedEvent(event) ? <EventCancellation'));
});

const valid = { ...emptyForm, title: 'Workshop in Bandung', category: 'Workshop', description: 'Making art',
  format: 'in_person', day: '2030-01-15', startTime: '09:00', endTime: '12:00',
  location: 'Bandung', capacity: '40', deadline: '2030-01-10', waitlist: true };
const today = '2026-11-22';
test('new organizer draft requires title, not placeholder events', () => {
  assert.match(validateForm(emptyForm, 1, today), /event name/i);
  assert.equal(validateForm(valid, 1, today), null);
});
test('events can be created for a trip several months ahead', () => {
  assert.equal(validateForm(valid, 2, today), null);
  assert.equal(validateForm(valid, 3, today), null);
  assert.equal(toEventPayload(valid).starts_at, '2030-01-15T02:00:00.000Z');
  assert.equal(toEventPayload(valid).ends_at, '2030-01-15T05:00:00.000Z');
});
test('WIB date conversion handles leap years and year boundaries', () => {
  assert.equal(toWibIso('2028-02-29', '00:00'), '2028-02-28T17:00:00.000Z');
  assert.equal(toWibIso('2027-01-01', '23:59'), '2027-01-01T16:59:00.000Z');
  assert.throws(() => toWibIso('2030-01-01', '26:00'));
});
test('editing draft uses Jakarta date and time without device timezone shifts', () => {
  const event = { title: valid.title, category: valid.category, description: valid.description, event_format: 'in_person',
    starts_at: '2030-01-15T02:00:00Z', ends_at: '2030-01-15T05:00:00Z', location: 'Bandung', capacity: 40,
    registration_closes_at: '2030-01-10T16:59:00Z', waitlist_enabled: true };
  const form = formFromEvent(event);
  assert.equal(form.day, '2030-01-15');
  assert.equal(form.startTime, '09:00');
  assert.equal(form.endTime, '12:00');
  assert.equal(localDay(event.registration_closes_at), '2030-01-10');
  assert.equal(localTime(event.registration_closes_at), '23:59');
});
test('invalid capacity, late deadlines, and duplicate question options are rejected', () => {
  assert.match(validateForm({ ...valid, capacity: '0' }, 3, today), /capacity/i);
  assert.match(validateForm({ ...valid, deadline: '2030-01-15' }, 3, today), /close before/i);
  assert.match(validateForm({ ...valid, interestPrompt: 'Which?', interestOptions: 'Art,art' }, 3, today), /distinct/i);
});
test('event end must be later than start and past days cannot be scheduled', () => {
  assert.match(validateForm({ ...valid, endTime: '08:00' }, 2, today), /End time/i);
  assert.match(validateForm({ ...valid, day: '2026-11-01' }, 2, today), /future/i);
});
test('optional registration questions are checked before API submission', () => {
  assert.match(validateForm({ ...valid, interestPrompt: 'Favorite sport?' }, 3, today), /2–6/i);
  assert.equal(validateForm({ ...valid, interestPrompt: 'Favorite sport?', interestOptions: 'Football, Badminton' }, 3, today), null);
});
test('draft questions respect backend limits and reject duplicate prompts or blank options', () => {
  const form = { interestPrompt: 'Topic?', interestOptions: 'Art, Music' };
  assert.equal(validateInterestQuestion(form, []), null);
  assert.match(validateInterestQuestion(form, [{ prompt: ' topic? ' }]), /already been added/i);
  assert.match(validateInterestQuestion(form, [{ prompt: 'A' }, { prompt: 'B' }, { prompt: 'C' }]), /three/i);
  assert.match(validateInterestQuestion({ ...form, interestOptions: 'Art,,Music' }, []), /distinct/i);
  assert.equal(validateInterestQuestion(emptyForm, [{ prompt: 'A' }, { prompt: 'B' }, { prompt: 'C' }]), null);
});
test('partial draft omits schedule rather than inventing a date', () => {
  const payload = toEventPayload({ ...emptyForm, title: 'Draft only' });
  assert.equal(payload.starts_at, null);
  assert.equal(payload.ends_at, null);
  assert.equal(payload.event_format, null);
  assert.equal(payload.registration_closes_at, null);
  assert.equal(payload.capacity, 40);
});

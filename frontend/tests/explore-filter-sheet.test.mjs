import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { calendarDays, canSelectDay, dateBounds, dateLabel, jakartaDay, selectableMonthRange, shiftDay, validDay } from '../src/participant/filterDates.ts';
import { eventQuery } from '../src/participant/api.ts';

const params = (date, now) => new URL(eventQuery({ date }, now), 'https://example.test').searchParams;

test('January trips can filter the entire month, inclusive of January 31 in WIB', () => {
  const query = params({ kind: 'range', start: '2027-01-01', end: '2027-01-31' });
  assert.equal(query.get('starts_from'), '2026-12-31T17:00:00.000Z');
  assert.equal(query.get('starts_before'), '2027-01-31T17:00:00.000Z');
  assert.equal(dateLabel({ kind: 'range', start: '2027-01-01', end: '2027-01-31' }), '1 Jan 2027 – 31 Jan 2027');
});

test('single-day selection includes that entire local date and excludes the following day', () => {
  const query = params({ kind: 'range', start: '2027-01-18', end: '2027-01-18' });
  assert.equal(query.get('starts_from'), '2027-01-17T17:00:00.000Z');
  assert.equal(query.get('starts_before'), '2027-01-18T17:00:00.000Z');
});

test('calendar handles February leap days and cross-year month shifting', () => {
  assert.equal(validDay('2028-02-29'), true);
  assert.equal(validDay('2027-02-29'), false);
  assert.equal(shiftDay('2026-12-31', 1), '2027-01-01');
  assert.ok(calendarDays(2028, 1).includes('2028-02-29'));
  assert.equal(calendarDays(2027, 0).filter(Boolean).length, 31);
});

test('rejects inverted or malformed custom ranges, never silently broadens to all events', () => {
  assert.throws(() => dateBounds({ kind: 'range', start: '2027-02-29', end: '2027-03-02' }));
  assert.throws(() => dateBounds({ kind: 'range', start: '2027-02-10', end: '2027-01-01' }));
});

test('today and tomorrow are Jakarta calendar days even if the device is elsewhere', () => {
  const now = new Date('2026-11-21T22:30:00Z'); // 22 Nov 05:30 WIB
  assert.equal(jakartaDay(now), '2026-11-22');
  assert.equal(params('today', now).get('starts_from'), '2026-11-21T17:00:00.000Z');
  assert.equal(params('tomorrow', now).get('starts_from'), '2026-11-22T17:00:00.000Z');
});

test('weekend covers Saturday/Sunday; Sunday selection shows today rather than next week', () => {
  const fri = new Date('2026-11-20T03:00:00Z');
  assert.equal(params('weekend', fri).get('starts_from'), '2026-11-20T17:00:00.000Z');
  assert.equal(params('weekend', fri).get('starts_before'), '2026-11-22T17:00:00.000Z');
  const sun = new Date('2026-11-21T20:00:00Z');
  assert.equal(params('weekend', sun).get('starts_from'), '2026-11-21T17:00:00.000Z');
  assert.equal(params('weekend', sun).get('starts_before'), '2026-11-22T17:00:00.000Z');
});

test('all locations and actual event locations use existing backend location search', () => {
  assert.equal(new URL(eventQuery({ location: 'all' }), 'https://example.test').searchParams.has('location'), false);
  assert.equal(new URL(eventQuery({ location: 'Dago, Bandung' }), 'https://example.test').searchParams.get('location'), 'Dago, Bandung');
});

test('Explore replaces inline menus with Expo Go-compatible sheets and entire-month selection', () => {
  const explore = readFileSync(new URL('../src/participant/ExploreScreen.tsx', import.meta.url), 'utf8');
  const sheet = readFileSync(new URL('../src/participant/FilterSheets.tsx', import.meta.url), 'utf8');
  assert.match(explore, /<LocationFilterSheet /);
  assert.match(explore, /<DateFilterSheet /);
  assert.doesNotMatch(explore, /showDate \? <View style=\{styles.menu\}/);
  assert.match(sheet, /<Modal /);
  assert.match(sheet, /onRequestClose=\{onClose\}/);
  assert.match(sheet, /Select whole month/);
  assert.match(sheet, /disabled=\{disabled\}/);
});


test('past calendar dates are disabled by WIB day, while today and future remain selectable', () => {
  assert.equal(canSelectDay('2026-11-21', '2026-11-22'), false);
  assert.equal(canSelectDay('2026-11-22', '2026-11-22'), true);
  assert.equal(canSelectDay('2027-01-15', '2026-11-22'), true);
  assert.equal(canSelectDay('2027-02-29', '2026-11-22'), false);
});

test('selecting the current month excludes past days; future months remain complete', () => {
  assert.deepEqual(selectableMonthRange(2026, 10, '2026-11-22'), { start: '2026-11-22', end: '2026-11-30' });
  assert.equal(selectableMonthRange(2026, 9, '2026-11-22'), null);
  assert.deepEqual(selectableMonthRange(2027, 0, '2026-11-22'), { start: '2027-01-01', end: '2027-01-31' });
  assert.deepEqual(selectableMonthRange(2028, 1, '2028-02-28'), { start: '2028-02-28', end: '2028-02-29' });
});

test('custom-date UI disables past calendar cells and previous-month navigation', () => {
  const sheet = readFileSync(new URL('../src/participant/FilterSheets.tsx', import.meta.url), 'utf8');
  assert.match(sheet, /const disabled = !canSelectDay\(day, today\)/);
  assert.match(sheet, /disabled=\{disabled\}/);
  assert.match(sheet, /previousMonthDisabled/);
  assert.match(sheet, /if \(!canSelectDay\(day\)\) return;/);
  assert.match(sheet, /Select remaining days/);
});


test('backdrop is always dimmed and stationary; only the sheet slides', () => {
  const sheet = readFileSync(new URL('../src/participant/FilterSheets.tsx', import.meta.url), 'utf8');
  assert.match(sheet, /animationType="none"/);
  assert.doesNotMatch(sheet, /animationType="slide"/);
  // A fixed full-screen backdrop is more reliable on Android than an animated overlay
  // whose native-driver opacity may not be attached when a transparent Modal first mounts.
  assert.match(sheet, /backdrop: \{ flex: 1, justifyContent: 'flex-end', backgroundColor: 'rgba\(17,38,50,0\.42\)' \}/);
  assert.doesNotMatch(sheet, /opacity: dimOpacity/);
  assert.match(sheet, /transform: \[\{ translateY: sheetOffset \}\]/);
  assert.match(sheet, /if \(finished && !visible\) setMounted\(false\)/);
  assert.match(sheet, /useNativeDriver: true/);
});

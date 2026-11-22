import test from 'node:test';
import assert from 'node:assert/strict';
import { hourOptions, minuteOptions, selectableMinutes } from '../src/organizer/timeOptions.ts';

test('time picker offers 24 hours and five-minute increments', () => {
  assert.equal(hourOptions.length, 24);
  assert.deepEqual([hourOptions[0], hourOptions.at(-1)], ['00', '23']);
  assert.deepEqual(minuteOptions, ['00','05','10','15','20','25','30','35','40','45','50','55']);
});

test('time picker preserves an existing off-grid minute when editing', () => {
  const options = selectableMinutes('09:07');
  assert.equal(options.length, 13);
  assert.ok(options.includes('07'));
  assert.deepEqual(selectableMinutes('12:30'), minuteOptions);
  assert.deepEqual(selectableMinutes('25:99'), minuteOptions);
});

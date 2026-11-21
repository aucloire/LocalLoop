import test from 'node:test';
import assert from 'node:assert/strict';
import {
  destination, isRole, newStoredSession, parseProfile, parseStoredSession, parseToken,
  registrationError, signInError,
} from '../src/lib/contracts.ts';

test('only participant and organizer are valid roles', () => {
  assert.equal(isRole('participant'), true);
  assert.equal(isRole('organizer'), true);
  for (const x of ['admin', 'both', 'ORGANIZER', null, [], '']) assert.equal(isRole(x), false);
});
test('login uses the server account role to choose navigation', () => {
  assert.equal(destination('organizer'), '/organizer-home');
  assert.equal(destination('participant'), '/participant-home');
});
test('registration enforces 12–128 character passwords and nonempty name', () => {
  assert.match(registrationError('Name', 'a@b.com', 'short'), /12–128/);
  assert.match(registrationError(' ', 'a@b.com', 'A'.repeat(12)), /name/);
  assert.equal(registrationError(' Ada ', 'ada@example.com', 'A'.repeat(12)), null);
  assert.equal(signInError('ada@example.com', 'any-password'), null);
  assert.match(signInError('wrong', 'secret'), /email/);
});
test('rejects unrecognized server profile roles', () => {
  assert.throws(() => parseProfile({id: 'one', email: 'a@b.com', full_name: null, role: 'admin'}));
  assert.deepEqual(parseProfile({id: 'one', email: 'a@b.com', full_name: null, role: 'participant'}),
    {id: 'one', email: 'a@b.com', full_name: null, role: 'participant'});
});
test('token parser requires an expiring bearer token', () => {
  assert.throws(() => parseToken({access_token: 'secret', token_type: 'Basic', expires_in: 100}));
  assert.deepEqual(parseToken({access_token: 'abc', token_type: 'bearer', expires_in: 3600}),
    {access_token: 'abc', token_type: 'bearer', expires_in: 3600});
});
test('stored token expires early and cannot be revived from malformed storage', () => {
  const session = newStoredSession({access_token: 'abc', token_type: 'bearer', expires_in: 3600}, 1000);
  assert.equal(session.expiresAt, 3571000);
  assert.deepEqual(parseStoredSession(JSON.stringify(session), 2000), session);
  assert.equal(parseStoredSession(JSON.stringify(session), session.expiresAt), null);
  assert.equal(parseStoredSession('{not json'), null);
  assert.equal(parseStoredSession(JSON.stringify({token: 'abc', expiresAt: 'tomorrow'})), null);
});

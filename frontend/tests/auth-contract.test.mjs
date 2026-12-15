import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import {
  destination, sessionIdentity, sessionRouteAllowed, isRole, newStoredSession, parseProfile, parseStoredSession, parseToken,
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

test('every declared route has an explicit access policy and unknown routes fail closed', () => {
  const layout = readFileSync(new URL('../app/_layout.tsx', import.meta.url), 'utf8');
  const routes = [...layout.matchAll(/<Stack.Screen name="([^"]+)"/g)].map(match => match[1]);
  const guest = { kind: 'signedOut' };
  const loading = { kind: 'loading' };
  const offline = { kind: 'offline' };
  const stored = { token: 'test', expiresAt: 10000 };
  const participant = { kind: 'signedIn', profile: { role: 'participant' }, stored };
  const organizer = { kind: 'signedIn', profile: { role: 'organizer' }, stored };
  assert.equal(routes.length, 28);
  assert.equal(new Set(routes).size, routes.length);
  for (const route of routes) {
    const entry = route === 'index';
    const publicRoute = ['login', 'register'].includes(route);
    const shared = route === 'account-settings';
    const org = route.startsWith('organizer-');
    assert.equal(sessionRouteAllowed(route, guest), entry || publicRoute, `${route}: guest`);
    assert.equal(sessionRouteAllowed(route, loading), entry, `${route}: loading`);
    assert.equal(sessionRouteAllowed(route, offline), entry, `${route}: offline`);
    assert.equal(sessionRouteAllowed(route, participant), entry || shared || (!publicRoute && !org), `${route}: participant`);
    assert.equal(sessionRouteAllowed(route, organizer), entry || shared || org, `${route}: organizer`);
  }
  for (const name of ['unregistered', 'constructor', '__proto__']) {
    assert.equal(sessionRouteAllowed(name, organizer), false);
  }
});
test('session identity distinguishes new logins without invalidating profile edits', () => {
  const stored = { token: 'test', expiresAt: 10000 };
  const state = { kind: 'signedIn', profile: { role: 'organizer', full_name: 'A' }, stored };
  assert.equal(sessionIdentity(state), stored);
  assert.equal(sessionIdentity({ ...state, profile: { ...state.profile, full_name: 'B' } }), stored);
  assert.notEqual(sessionIdentity({ ...state, stored: { ...stored } }), stored);
  assert.notEqual(sessionIdentity({ kind: 'signedOut' }), stored);
  assert.equal(sessionIdentity({ kind: 'offline' }), 'offline');
});
test('auth changes render usable content directly and clear history with a complete SDK 58 state', () => {
  const layout = readFileSync(new URL('../app/_layout.tsx', import.meta.url), 'utf8');
  const landing = readFileSync(new URL('../src/auth/SessionLanding.tsx', import.meta.url), 'utf8');
  assert.doesNotMatch(layout, /<Stack\.Protected/);
  assert.match(layout, /screenLayout=\{sessionScreenLayout\}/);
  assert.match(layout, /\(\{ route, children \}\) => <SessionRoute name=\{route.name\}>/);
  assert.match(layout, /sessionChanged = identity !== initialIdentity/);
  assert.match(layout, /if \(showLanding\) return <SessionLanding \/>/);
  assert.match(layout, /CommonActions\.reset\(\{ \.\.\.current, index: 0, routes: \[\{ name: 'index' \}\], history: \[\] \}\)/);
  assert.match(layout, /target: current.key/);
  assert.match(layout, /current.stale !== false/);
  assert.match(landing, /state.kind === 'signedOut'\) return <LoginScreen/);
  assert.match(landing, /state.profile.role === 'organizer' \? <DashboardScreen \/> : <DiscoverScreen \/>/);
  assert.doesNotMatch(landing, /<Redirect\b/);
  assert.match(landing, /Connection unavailable/);
});

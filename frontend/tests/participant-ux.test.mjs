import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { availableCategories, eventQuery } from '../src/participant/api.ts';
const source = file => readFileSync(new URL(file, new URL('../', import.meta.url)), 'utf8');

test('all Explore filters use visible contrast for selected and unselected chips', () => {
  const screen = source('src/participant/ExploreScreen.tsx');
  assert.match(screen, /selected \? theme\.blue :/);
  assert.match(screen, /selected && styles\.chipSelectedText/);
  assert.match(screen, /chipSelectedText: \{ color: '#FFFFFF' \}/);
  assert.doesNotMatch(screen, /specialCategory/);
});
test('Explore includes Figma chips, Discover shortcuts, and actual catalog categories without duplicates', () => {
  const result = availableCategories([
    {category: 'Outdoors'}, {category: 'Art'}, {category: 'sports'}, {category: null},
  ], 'ART');
  for (const name of ['All', 'Workshop', 'Sports', 'Community', 'Music', 'Outdoors', 'Social']) assert.ok(result.includes(name));
  assert.equal(result.filter(name => name.toLowerCase() === 'art').length, 1);
  assert.equal(result.filter(name => name.toLowerCase() === 'sports').length, 1);
  assert.equal(new URL(eventQuery({category: 'Art'}), 'https://example.test').searchParams.get('category'), 'Art');
});
test('sign out is English, icon-labeled and requires explicit confirmation', () => {
  const screen = source('src/participant/ProfileScreen.tsx');
  assert.match(screen, /Alert\.alert\('Sign out of LocalLoop\?'/);
  assert.match(screen, /style: 'destructive'/);
  assert.match(screen, /name="log-out-outline"/);
  assert.doesNotMatch(screen, /Keluar|Notifikasi|Mode pengguna/);
  assert.doesNotMatch(screen, /onPress=\{\(\) => void signOut\(\)\}/);
});
test('registration labels are in English', () => {
  const screen = source('src/participant/RegistrationScreen.tsx');
  assert.match(screen, /Interest questions \(optional\)/);
  assert.match(screen, /Data usage consent/);
  assert.doesNotMatch(screen, /Pertanyaan|Persetujuan/);
});
test('primary button uses Figma disabled fill and muted text, with action disabled during busy', () => {
  const screen = source('src/ui/Elements.tsx');
  assert.match(screen, /disabled=\{busy \|\| disabled\}/);
  assert.match(screen, /buttonDisabled: \{ backgroundColor: '#C6D3DB'/);
  assert.match(screen, /buttonLabelDisabled: \{ color: theme\.muted \}/);
  assert.match(screen, /accessibilityState=\{\{ disabled: busy \|\| disabled, busy \}\}/);
});

test('closed registration stays disabled; cancellation uses a guarded confirmation screen', () => {
  const detail = source('src/participant/EventDetailScreen.tsx');
  assert.match(detail, /disabled=\{!canJoin\}/);
  assert.match(detail, /joinDisabled: \{ backgroundColor: '#C6D3DB'/);

  const participation = source('src/participant/ParticipationScreen.tsx');
  assert.ok(participation.includes("pathname: '/cancel-registration/[id]'"));
  assert.doesNotMatch(participation, /await cancelRegistration\(/);

  const confirmation = source('src/participant/CancelRegistrationScreen.tsx');
  assert.ok(confirmation.includes("disabled={busy || registration.status === 'cancelled'}"));
  assert.ok(confirmation.includes("if (!registration || registration.status === 'cancelled' || busy) return;"));
  assert.ok(confirmation.includes('await cancelRegistration(registration.event_id, token)'));
  assert.ok(confirmation.includes('Keep registration'));
  assert.ok(source('app/_layout.tsx').includes('name="cancel-registration/[id]"'));
});

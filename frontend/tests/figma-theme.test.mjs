import test from 'node:test';
import assert from 'node:assert/strict';
import { theme } from '../src/theme.ts';

// Values inspected directly in Figma: Final Screens A01/A02 and Components.
test('screen, typography and component palette matches Figma', () => {
  assert.equal(theme.cream, '#FFFBF3');
  assert.equal(theme.ink, '#243B4A');
  assert.equal(theme.blue, '#23648C');
  assert.equal(theme.muted, '#667783');
  assert.equal(theme.paleBlue, '#D7F3FF');
  assert.equal(theme.palePink, '#FFC0C3');
  assert.equal(theme.yellow, '#FFE780');
  assert.equal(theme.surface, '#FFFFFF');
  assert.equal(theme.border, '#000000');
});
test('Figma gives each UI element its own radius and spacing', () => {
  assert.equal(theme.screenRadius, 24);
  assert.equal(theme.fieldRadius, 16);
  assert.equal(theme.primaryButtonRadius, 25);
  assert.equal(theme.accountSelectorRadius, 18);
  assert.equal(theme.accountSelectedRadius, 14);
  assert.equal(theme.horizontalPadding, 24);
  assert.equal(theme.fieldHorizontalPadding, 16);
  assert.equal(theme.fieldVerticalPadding, 12);
  assert.equal(theme.fieldGap, 7);
  assert.equal(theme.accountSelectorPadding, 5);
  assert.equal(theme.accountSelectorHeight, 55);
  assert.equal(theme.primaryButtonHeight, 50);
});

import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { theme } from '../src/theme.ts';

const read = path => readFileSync(new URL(path, import.meta.url), 'utf8');
test('Inter Regular, Medium and Bold are loaded for launch and auth screens', () => {
  const root = read('../app/_layout.tsx');
  const fontMap = root.match(/useFonts\(\s*\{([^}]+)\}\s*\)/);
  assert.ok(fontMap, 'Root layout must load the bundled Inter fonts');
  const fonts = fontMap[1].split(',').map(font => font.trim());
  for (const font of ['Inter_400Regular', 'Inter_500Medium', 'Inter_700Bold']) {
    assert.ok(fonts.includes(font), `Missing loaded font: ${font}`);
  }
  assert.equal(theme.fontRegular, 'Inter_400Regular');
  assert.equal(theme.fontMedium, 'Inter_500Medium');
  assert.equal(theme.fontBold, 'Inter_700Bold');
});
test('authentication fields match Figma 15px and 7px spacing', () => {
  const el = read('../src/ui/Elements.tsx');
  const screen = read('../src/ui/AuthScreen.tsx');
  assert.equal(theme.authFieldSpacing, 15);
  assert.equal(theme.fieldGap, 7);
  assert.match(el, /gap: theme\.fieldGap/);
  assert.match(screen, /gap: theme\.authFieldSpacing/);
});
test('Figma back button uses 36px blue circle and centered brand', () => {
  const el = read('../src/ui/Elements.tsx');
  assert.match(el, /width: 36, height: 36, borderRadius: 18, backgroundColor: theme\.paleBlue/);
  assert.match(el, /brandRow: \{ flexDirection: 'row', alignItems: 'center' \}/);
});
test('password controls support show and hide, without spaced bullets', () => {
  const el = read('../src/ui/Elements.tsx');
  const login = read('../src/auth/SessionLanding.tsx');
  assert.match(el, /secureTextEntry=\{password && !visible\}/);
  assert.match(el, /eye-off-outline/);
  assert.match(el, /eye-outline/);
  assert.doesNotMatch(login, /••••/);
});
test('authentication redirects use underlined regular text like Figma', () => {
  const el = read('../src/ui/Elements.tsx');
  assert.match(el, /linkAction: \{ textDecorationLine: 'underline' \}/);
  assert.match(el, /fontFamily: theme\.fontRegular/);
});

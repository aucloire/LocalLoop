/** Exact color and surface geometry sampled from LocalLoop Figma (22 November 2026).
 * Sources: "LocalLoop — Final Screens" A01/A02 and "LocalLoop — Components".
 * Component-specific radii and padding intentionally differ; do not use one radius for everything.
 */
export const theme = {
  cream: '#FFFBF3',    // Screen A01/A02 background
  ink: '#243B4A',      // Heading and field value
  blue: '#23648C',     // Brand and primary button
  muted: '#667783',    // Secondary text
  surface: '#FFFFFF',  // Field and selector surface
  border: '#000000',   // 1px input/selector stroke in Figma
  paleBlue: '#D7F3FF', // Component: Information Card / Baby Blue
  palePink: '#FFC0C3', // Component: Information Card / Pink and role selected
  yellow: '#FFE780',   // Component: Information Card / Yellow
  danger: '#B83342',   // Application error color; not a measured Figma token
  radius: 16,         // Input fields only (compatibility alias)
  fieldRadius: 16,
  primaryButtonRadius: 25,
  accountSelectorRadius: 18,
  accountSelectedRadius: 14,
  screenRadius: 24,
  fontRegular: 'Inter_400Regular',
  fontMedium: 'Inter_500Medium',
  fontBold: 'Inter_700Bold',
  screenHeaderGap: 16,
  screenBodyGap: 20,
  authFieldSpacing: 15,
  brandBackGap: 20,
  horizontalPadding: 24,
  screenTopPadding: 42,
  fieldHorizontalPadding: 16,
  fieldVerticalPadding: 12,
  fieldGap: 7,
  accountSelectorPadding: 5,
  accountSelectorHeight: 55,
  primaryButtonHeight: 50,
} as const;

/** Geometry of Figma A00 · Splash (154:775), in reference-frame pixels. */
export const launchDesign = {
  width: 390,
  height: 844,
  illustrationWidth: 326,
  illustrationHeight: 304,
  lockupHeight: 404,
  bottomPadding: 24,
  accentBand: 164,
} as const;

const transformed = { left: -144, top: -132.985748, width: 627.603978, height: 1131.12873, rotation: 0 };
const local = {
  left: transformed.left + (transformed.width - 509.973267) / 2,
  top: transformed.top + (transformed.height - 1080.896362) / 2,
  width: 509.973267, height: 1080.896362, rotation: 6.418168,
};
const clipped = { left: 0, top: 0, width: launchDesign.width, height: launchDesign.height, rotation: 0 };
const accentExports = [clipped, transformed, local] as const;

export function accentGeometry(width: number, height: number) {
  const ratio = width / height;
  return accentExports.reduce((best, candidate) =>
    Math.abs(candidate.width / candidate.height - ratio) < Math.abs(best.width / best.height - ratio)
      ? candidate : best, clipped as (typeof accentExports)[number]);
}

export function launchGeometry(width: number, height: number) {
  const scale = Math.min(width / launchDesign.width, height / launchDesign.height);
  const accentScale = Math.min(width / launchDesign.width, height / (2 * launchDesign.accentBand + launchDesign.lockupHeight + launchDesign.bottomPadding));
  return {
    scale,
    accentScale,
    lockupLeft: (width - launchDesign.illustrationWidth * scale) / 2,
    lockupTop: (height - (launchDesign.lockupHeight + launchDesign.bottomPadding) * scale) / 2,
  };
}

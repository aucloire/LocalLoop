import type { PosterCrop } from '../organizer/posterApi';

export type PosterSize = { width: number; height: number };
const clamp = (value: number) => Math.max(0, Math.min(1, value));

/** Cover can crop an image even at 1x zoom; compute overflow from its natural aspect ratio. */
export function posterGeometry(frame: PosterSize, image: PosterSize, crop: PosterCrop, fit: 'cover' | 'contain') {
  const scale = (fit === 'cover'
    ? Math.max(frame.width / image.width, frame.height / image.height) * crop.zoom
    : Math.min(frame.width / image.width, frame.height / image.height));
  const width = image.width * scale;
  const height = image.height * scale;
  const overflowX = Math.max(0, width - frame.width);
  const overflowY = Math.max(0, height - frame.height);
  return {
    width, height, overflowX, overflowY,
    left: overflowX > 0 ? -overflowX * crop.focus_x : (frame.width - width) / 2,
    top: overflowY > 0 ? -overflowY * crop.focus_y : (frame.height - height) / 2,
  };
}

export function draggedPosterCrop(frame: PosterSize, image: PosterSize, initial: PosterCrop, dx: number, dy: number): PosterCrop {
  const { overflowX, overflowY } = posterGeometry(frame, image, initial, 'cover');
  return {
    ...initial,
    focus_x: overflowX > 0 ? clamp(initial.focus_x - dx / overflowX) : initial.focus_x,
    focus_y: overflowY > 0 ? clamp(initial.focus_y - dy / overflowY) : initial.focus_y,
  };
}

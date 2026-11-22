import { apiBaseUrl, ApiError } from '../api/client';
import { request } from '../api/client';

export type PosterCrop = { focus_x: number; focus_y: number; zoom: number };
export const defaultPosterCrop: PosterCrop = { focus_x: 0.5, focus_y: 0.5, zoom: 1 };

export const updatePosterFraming = (id: number, crop: PosterCrop, token: string) =>
  request(`/api/organizer/events/${id}/poster/framing`, { method: 'PATCH', token, body: crop });
export const removeEventPoster = (id: number, token: string) =>
  request(`/api/organizer/events/${id}/poster`, { method: 'DELETE', token });

export async function uploadEventPoster(id: number, uri: string, token: string): Promise<{ poster_file: string }> {
  const body = new FormData();
  const name = uri.toLowerCase();
  const type = name.endsWith('.png') ? 'image/png' : name.endsWith('.webp') ? 'image/webp' : 'image/jpeg';
  body.append('file', { uri, name: `poster.${type.split('/')[1]}`, type } as unknown as Blob);
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 30000);
  let response: Response;
  try {
    response = await fetch(`${apiBaseUrl()}/api/organizer/events/${id}/poster`, {
      method: 'PUT', headers: { Authorization: `Bearer ${token}`, Accept: 'application/json' }, body,
      signal: controller.signal,
    });
  } catch {
    throw new ApiError(0, 'NETWORK', 'Poster upload failed or timed out. Check your connection.');
  } finally { clearTimeout(timeout); }
  const result: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = result && typeof result === 'object' ? result as { message?: string; code?: string } : {};
    throw new ApiError(response.status, detail.code || 'POSTER_ERROR', detail.message || 'Poster upload failed.');
  }
  return result as { poster_file: string };
}

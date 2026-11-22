import { apiBaseUrl, ApiError } from '../api/client';
import { request } from '../api/client';
import { File } from 'expo-file-system';
import { fetch as expoFetch } from 'expo/fetch';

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
  // Expo fetch accepts Blob/File parts, not React Native's { uri, name, type } shim.
  body.append('file', new File(uri), `poster.${type.split('/')[1]}`);
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 90000);
  let response: Response;
  try {
    response = await expoFetch(`${apiBaseUrl()}/api/organizer/events/${id}/poster`, {
      method: 'PUT', headers: { Authorization: `Bearer ${token}`, Accept: 'application/json' }, body,
      signal: controller.signal,
    });
  } catch (error) {
    if (controller.signal.aborted) {
      throw new ApiError(0, 'TIMEOUT', 'Poster upload timed out after 90 seconds. Check the gateway logs before retrying.');
    }
    const reason = error instanceof Error ? ` (${error.message})` : '';
    throw new ApiError(0, 'NETWORK', `Poster upload could not reach the API${reason}. Check your server connection and gateway logs.`);
  } finally { clearTimeout(timeout); }
  const result: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = result && typeof result === 'object' ? result as { message?: string; code?: string } : {};
    throw new ApiError(response.status, detail.code || 'POSTER_ERROR', detail.message || 'Poster upload failed.');
  }
  if (!result || typeof result !== 'object' || !('poster_file' in result) || typeof result.poster_file !== 'string') {
    throw new ApiError(response.status, 'POSTER_RESPONSE', 'The upload returned an invalid response. Reopen the event before retrying.');
  }
  return { poster_file: result.poster_file };
}

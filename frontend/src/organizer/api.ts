/** Owner-scoped organizer endpoints. All event state comes from the LocalLoop API. */
import { ApiError, request, userFacingError } from '../api/client';

export type OrganizerEvent = {
  id: number; title: string; status: 'draft' | 'published' | 'cancelled'; capacity: number;
  waitlist_enabled: boolean; category: string | null; description: string | null;
  poster_file: string | null; poster_focus_x: number; poster_focus_y: number; poster_zoom: number;
  registration_opens_at: string | null; registration_closes_at: string | null;
  event_format: 'in_person' | 'online' | null; starts_at: string | null; ends_at: string | null;
  location: string | null; latitude: number | null; longitude: number | null;
  venue_type: 'indoor' | 'outdoor' | 'mixed' | 'unknown' | null;
  courtslot_facility_id?: string | null;
};
export type OrganizerDashboard = {
  event_count: number; draft_events: number; published_events: number; cancelled_events: number;
  confirmed_registrations: number; waitlisted_registrations: number; checked_in: number;
};
export type ParticipationSummary = { reconfirmation_unanswered: number; confirmed: number; waitlisted: number; checked_in: number; event_id: number;
  cancelled: number; pending_offers: number; reconfirmed_attending: number;
  reconfirmed_not_attending: number; reconfirmed_unsure: number;
};
export type InterestQuestion = { id: number; prompt: string; options: string[] };
export type EventPayload = {
  title: string; capacity: number; waitlist_enabled: boolean;
  category: string | null; description: string | null;
  event_format: 'in_person' | 'online' | null;
  starts_at: string | null; ends_at: string | null; location: string | null;
  latitude: number | null; longitude: number | null; venue_type: OrganizerEvent['venue_type'];
  courtslot_facility_id: string | null; registration_closes_at: string | null;
};
export const getOrganizerEvents = (token: string) => request<{ items: OrganizerEvent[] }>('/api/organizer/events', { token });
export const getOrganizerDashboard = (token: string) => request<OrganizerDashboard>('/api/organizer/dashboard', { token });
export const getOrganizerEvent = (id: number, token: string) => request<OrganizerEvent>(`/api/organizer/events/${id}`, { token });
export const getParticipationSummary = (id: number, token: string) => request<ParticipationSummary>(`/api/events/${id}/participation-summary`, { token });
export type ParticipantRosterItem = {
  registration_id: number; participant_id: string; full_name: string | null;
  status: 'confirmed' | 'waitlisted' | 'cancelled'; registered_at: string;
  reconfirmation_intent: 'attending' | 'not_attending' | 'unsure' | null;
  checked_in_at: string | null;
};
export const getEventParticipants = (id: number, token: string) =>
  request<{ items: ParticipantRosterItem[] }>(`/api/events/${id}/participants`, { token });
export const checkInParticipant = (id: number, participantId: string, token: string) =>
  request<{ checked_in: boolean }>(`/api/events/${id}/checkins`, {
    method: 'POST', token, body: { participant_id: participantId },
  });
export const getInterestQuestions = (id: number, token: string) => request<{ items: InterestQuestion[] }>(`/api/organizer/events/${id}/interest-questions`, { token });
export const createDraft = (payload: EventPayload, token: string) => request<{ id: number; status: 'draft' }>('/api/events', { token, method: 'POST', body: payload });
export const updateDraft = (id: number, payload: EventPayload, token: string) => request(`/api/events/${id}`, { token, method: 'PATCH', body: payload });
export const publishDraft = (id: number, token: string) => request(`/api/events/${id}/publish`, { token, method: 'POST' });
export async function cancelOrganizerEvent(id: number, reason: string, token: string): Promise<{ status: 'cancelled'; changed: boolean }> {
  const result = await request<{ status: 'cancelled'; changed: boolean }>(`/api/events/${id}/cancel`, {
    token, method: 'POST', body: { reason: reason.trim() },
  });
  if (!result || result.status !== 'cancelled' || typeof result.changed !== 'boolean') {
    throw new Error('Unexpected cancellation response.');
  }
  return result;
}
export type PublishedEventChanges = Partial<Pick<OrganizerEvent, 'title' | 'category' | 'description' | 'starts_at' | 'ends_at' | 'location' | 'latitude' | 'longitude' | 'venue_type' | 'courtslot_facility_id'>>;
export const updatePublishedEvent = (id: number, changes: PublishedEventChanges, token: string) =>
  request<{ changed: boolean; participants_notified: number }>(`/api/events/${id}/published`, { token, method: 'PATCH', body: changes });
export { uploadEventPoster, removeEventPoster, updatePosterFraming } from './posterApi';
export const addInterestQuestion = (id: number, prompt: string, options: string[], token: string) => request<InterestQuestion>(`/api/events/${id}/interest-questions`, { token, method: 'POST', body: { prompt, options } });

/** An event with a known end time in the past is completed, not a new backend status. */
export function eventDisplayStatus(event: OrganizerEvent, now = new Date()): 'Draft' | 'Published' | 'Completed' | 'Cancelled' {
  if (event.status === 'draft') return 'Draft';
  if (event.status === 'cancelled') return 'Cancelled';
  if (event.ends_at && new Date(event.ends_at).getTime() < now.getTime()) return 'Completed';
  return 'Published';
}
export function wibDate(value: string | null): string {
  if (!value) return 'Not scheduled yet';
  return new Intl.DateTimeFormat('en-GB', { timeZone: 'Asia/Jakarta', day: 'numeric', month: 'short', year: 'numeric' }).format(new Date(value));
}
export function wibTime(value: string | null): string {
  if (!value) return 'Time TBA';
  return new Intl.DateTimeFormat('en-GB', { timeZone: 'Asia/Jakarta', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }).format(new Date(value)) + ' WIB';
}
/** Avoid locale-dependent YYYY-MM-DD formatting: Intl.formatToParts is stable. */

export { emptyForm, formFromEvent, validateForm, toEventPayload, toWibIso } from './eventForm';
export type { EventForm } from './eventForm';

/** Account-specific auth copy is misleading for organizer event conflicts. */
export function organizerError(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.status === 409) return error.message || 'This activity cannot be changed in its current state.';
    if (error.status === 422) return 'Please review the event details and try again.';
    if (error.status === 403) return 'Only the owning organizer may change this activity.';
    if (error.status === 404) return 'This activity is no longer available.';
  }
  return userFacingError(error);
}

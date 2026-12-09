/** The participant flow consumes implemented LocalLoop endpoints only. No mocked catalog data. */
import { request } from '../api/client.ts';
import { dateBounds, type DateFilter } from './filterDates.ts';
export type { DateFilter } from './filterDates.ts';

export type Event = {
  id: number;
  title: string;
  status: 'published';
  capacity: number;
  waitlist_enabled: boolean;
  category?: string | null;
  poster_file?: string | null;
  poster_focus_x?: number;
  poster_focus_y?: number;
  poster_zoom?: number;
  description?: string | null;
  event_format?: 'in_person' | 'online' | null;
  starts_at?: string | null;
  ends_at?: string | null;
  location?: string | null;
  registration_opens_at?: string | null;
  registration_closes_at?: string | null;
};
export type MyRegistration = {
  id: number;
  event_id: number;
  event_title: string;
  event_status: 'draft' | 'published' | 'cancelled';
  event_starts_at: string | null;
  event_ends_at: string | null;
  event_location: string | null;
  status: 'confirmed' | 'waitlisted' | 'cancelled';
  registered_at: string;
  reconfirmation_intent: 'attending' | 'not_attending' | 'unsure' | null;
  checked_in_at: string | null;
};
export type RegistrationResult = { id: number; event_id: number; status: 'confirmed' | 'waitlisted' };
/** Figma Explore's featured filters plus Discover's shortcuts. The API supports any
 * category string, so the list is extended from real published events at runtime.
 */
export const featuredCategories = ['Workshop', 'Sports', 'Community', 'Music', 'Outdoors', 'Social'] as const;
export type EventCategory = string;
export function availableCategories(events: Pick<Event, 'category'>[], requested?: string): string[] {
  const result = ['All', ...featuredCategories];
  const add = (value: string | null | undefined) => {
    const trimmed = value?.trim();
    if (trimmed && !result.some(item => item.toLowerCase() === trimmed.toLowerCase())) result.push(trimmed);
  };
  add(requested);
  for (const event of events) add(event.category);
  return result;
}

export type LocationFilter = string; // 'all' or an actual published event location

export function eventQuery(options: {
  q?: string; category?: string; date?: DateFilter; location?: LocationFilter;
}, now = new Date()): string {
  const params = new URLSearchParams();
  if (options.q?.trim()) params.set('q', options.q.trim().slice(0, 100));
  if (options.category && options.category !== 'All') params.set('category', options.category);
  if (options.location && options.location !== 'all') {
    const value = options.location.trim().slice(0, 100);
    // Preserve the legacy Bandung filter spelling for existing callers/tests.
    if (value) params.set('location', value.toLowerCase() === 'bandung' ? 'Bandung' : value);
  }
  const bounds = dateBounds(options.date, now);
  if (bounds) {
    params.set('starts_from', bounds.from);
    params.set('starts_before', bounds.before);
  }
  const encoded = params.toString();
  return `/api/events${encoded ? `?${encoded}` : ''}`;
}

export function fetchEvents(options: Parameters<typeof eventQuery>[0] = {}): Promise<{ items: Event[] }> {
  return request(eventQuery(options));
}
export function fetchEvent(id: number): Promise<Event> {
  return request(`/api/events/${id}`);
}
export type InterestQuestion = { id: number; event_id: number; prompt: string; options: string[] };
export type InterestAnswer = { question_id: number; answer: string };
export async function fetchInterestQuestions(id: number): Promise<{ items: InterestQuestion[] }> {
  const result = await request<{ items: InterestQuestion[] }>(`/api/events/${id}/interest-questions`);
  if (!Array.isArray(result?.items) || result.items.length > 3 ||
      new Set(result.items.map(question => question?.id)).size !== result.items.length ||
      result.items.some(question => !question || question.event_id !== id || !Number.isSafeInteger(question.id) ||
        question.id < 1 || typeof question.prompt !== 'string' || !Array.isArray(question.options) ||
        question.options.length < 2 || question.options.length > 6 ||
        question.options.some(option => typeof option !== 'string' || !option.trim()) ||
        new Set(question.options).size !== question.options.length)) {
    throw new Error('Invalid interest questions response.');
  }
  return result;
}
/** Only answers matching the current event's real question IDs/options may leave the device. */
export function selectedInterestAnswers(id: number, questions: InterestQuestion[], selections: Record<number, string>, consent: boolean): InterestAnswer[] {
  if (!consent) return [];
  const seen = new Set<number>();
  return questions.flatMap(question => {
    const answer = selections[question.id];
    if (question.event_id !== id || !Number.isSafeInteger(question.id) || question.id < 1 ||
        seen.has(question.id) || typeof answer !== 'string' || !question.options.includes(answer)) return [];
    seen.add(question.id);
    return [{ question_id: question.id, answer }];
  }).slice(0, 3);
}
export function registrationPayload(id: number, questions: InterestQuestion[], selections: Record<number, string>, consent: boolean) {
  const answers = selectedInterestAnswers(id, questions, selections, consent);
  return { join_waitlist: true, interest_consent: consent && answers.length > 0, interest_answers: answers };
}
export function fetchMyRegistrations(token: string): Promise<{ items: MyRegistration[] }> {
  return request('/api/registrations/me', { token });
}
export function createRegistration(id: number, token: string, consent: boolean, questions: InterestQuestion[] = [], selections: Record<number, string> = {}): Promise<RegistrationResult> {
  return request(`/api/events/${id}/registrations`, {
    method: 'POST', token, body: registrationPayload(id, questions, selections, consent),
  });
}
export function cancelRegistration(id: number, token: string): Promise<void> {
  return request(`/api/events/${id}/registrations/me`, { method: 'DELETE', token });
}

export function formatEventDate(iso: string | null | undefined, options: Intl.DateTimeFormatOptions = {}): string {
  if (!iso) return 'Date to be announced';
  const parsed = new Date(iso);
  if (!Number.isFinite(parsed.getTime())) return 'Date to be announced';
  return new Intl.DateTimeFormat('en-GB', {
    timeZone: 'Asia/Jakarta', day: 'numeric', month: 'short', ...options,
  }).format(parsed);
}
export function eventTime(iso: string | null | undefined): string {
  if (!iso || !Number.isFinite(new Date(iso).getTime())) return 'Time to be announced';
  return new Intl.DateTimeFormat('en-GB', {
    timeZone: 'Asia/Jakarta', hour: '2-digit', minute: '2-digit', hour12: false,
  }).format(new Date(iso)) + ' WIB';
}
export function registrationTab(item: MyRegistration, now = new Date()): 'Upcoming' | 'Waitlist' | 'Past' {
  if (item.status === 'cancelled' || item.event_status === 'cancelled') return 'Past';
  if (item.event_ends_at && new Date(item.event_ends_at).getTime() < now.getTime()) return 'Past';
  if (!item.event_ends_at && item.event_starts_at && new Date(item.event_starts_at).getTime() < now.getTime()) return 'Past';
  if (item.status === 'waitlisted') return 'Waitlist';
  return 'Upcoming';
}

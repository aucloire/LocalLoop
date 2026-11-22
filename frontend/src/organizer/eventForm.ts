import type { EventPayload, OrganizerEvent } from './api';

export function localDay(value: string | null): string {
  if (!value) return '';
  const parts = new Intl.DateTimeFormat('en-GB', { timeZone: 'Asia/Jakarta', year: 'numeric', month: '2-digit', day: '2-digit' }).formatToParts(new Date(value));
  const get = (type: string) => parts.find(p => p.type === type)?.value ?? '';
  return `${get('year')}-${get('month')}-${get('day')}`;
}
export function localTime(value: string | null): string {
  if (!value) return '';
  const parts = new Intl.DateTimeFormat('en-GB', { timeZone: 'Asia/Jakarta', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }).formatToParts(new Date(value));
  const get = (type: string) => parts.find(p => p.type === type)?.value ?? '';
  return `${get('hour')}:${get('minute')}`;
}
export function toWibIso(day: string, time: string): string {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(day) || !/^([01]\d|2[0-3]):[0-5]\d$/.test(time)) throw new Error('Choose a valid date and time.');
  const d = new Date(`${day}T${time}:00+07:00`);
  if (Number.isNaN(d.getTime())) throw new Error('Choose a valid date and time.');
  return d.toISOString();
}
export type EventForm = {
  title: string; category: string; description: string; format: 'in_person' | 'online';
  day: string; startTime: string; endTime: string; location: string;
  capacity: string; deadline: string; waitlist: boolean;
  interestPrompt: string; interestOptions: string;
};
export const emptyForm: EventForm = {
  title: '', category: '', description: '', format: 'in_person', day: '', startTime: '', endTime: '',
  location: '', capacity: '40', deadline: '', waitlist: true, interestPrompt: '', interestOptions: '',
};
export function formFromEvent(event: OrganizerEvent): EventForm {
  return {
    title: event.title, category: event.category || '', description: event.description || '',
    format: event.event_format || 'in_person', day: localDay(event.starts_at),
    startTime: localTime(event.starts_at), endTime: localTime(event.ends_at),
    location: event.location || '', capacity: String(event.capacity),
    deadline: localDay(event.registration_closes_at), waitlist: event.waitlist_enabled,
    interestPrompt: '', interestOptions: '',
  };
}
export function validateForm(form: EventForm, step: number, today: string): string | null {
  if (step === 1) {
    if (!form.title.trim() || form.title.trim().length > 200) return 'Enter an event name (1–200 characters).';
    if (form.category.trim().length > 64) return 'The category must be 64 characters or fewer.';
    if (form.description.trim().length > 2000) return 'The description must be 2,000 characters or fewer.';
  }
  if (step === 2) {
    if (!form.day || form.day < today) return 'Choose today or a future event date.';
    if (!form.startTime || !form.endTime) return 'Choose both a start and end time.';
    if (form.endTime <= form.startTime) return 'End time must be later than start time on the same day.';
    if (form.format === 'in_person' && !form.location.trim()) return 'Enter a location for an in-person event.';
    if (form.location.trim().length > 240) return 'The location must be 240 characters or fewer.';
    if (new Date(toWibIso(form.day, form.startTime)).getTime() <= Date.now()) return 'Choose a future event start time.';
  }
  if (step === 3) {
    if (!/^[1-9]\d*$/.test(form.capacity) || Number(form.capacity) > 1000000) return 'Enter a valid positive capacity.';
    if (form.deadline && form.deadline < today) return 'Registration cannot close on a past date.';
    if (form.deadline && !form.day) return 'Set the event date before its registration deadline.';
    if (form.deadline && toWibIso(form.deadline, '23:59') >= toWibIso(form.day, form.startTime)) return 'Registration must close before the activity starts.';
    if (form.interestPrompt.trim() || form.interestOptions.trim()) {
      const options = form.interestOptions.split(',').map(x => x.trim()).filter(Boolean);
      if (!form.interestPrompt.trim() || form.interestPrompt.trim().length > 240) return 'Enter a question of up to 240 characters.';
      if (options.length < 2 || options.length > 6 || options.some(x => x.length > 80) || new Set(options.map(x=>x.toLowerCase())).size !== options.length) return 'Provide 2–6 distinct comma-separated options (up to 80 characters each).';
    }
  }
  return null;
}
export function toEventPayload(form: EventForm): EventPayload {
  return {
    title: form.title.trim(), capacity: Number(form.capacity) || 1, waitlist_enabled: form.waitlist,
    category: form.category.trim() || null, description: form.description.trim() || null,
    event_format: form.day && form.startTime && form.endTime ? form.format : null,
    starts_at: form.day && form.startTime ? toWibIso(form.day, form.startTime) : null,
    ends_at: form.day && form.endTime ? toWibIso(form.day, form.endTime) : null,
    location: form.location.trim() || null,
    registration_closes_at: form.deadline ? toWibIso(form.deadline, '23:59') : null,
  };
}

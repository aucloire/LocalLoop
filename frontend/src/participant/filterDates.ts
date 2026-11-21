/** Date filtering uses Asia/Jakarta calendar days, not the phone's timezone.
 * The backend accepts UTC ISO strings on starts_from / starts_before.
 * The end is inclusive in the UI but exclusive in the API query.
 */
export type QuickDate = 'any' | 'today' | 'tomorrow' | 'week' | 'weekend';
export type DateFilter = QuickDate | { kind: 'range'; start: string; end: string };

export function jakartaDay(now = new Date()): string {
  const parts = new Intl.DateTimeFormat('en-GB', {
    timeZone: 'Asia/Jakarta', year: 'numeric', month: '2-digit', day: '2-digit',
  }).formatToParts(now);
  const part = (type: string) => parts.find(item => item.type === type)?.value ?? '';
  return `${part('year')}-${part('month')}-${part('day')}`;
}

export function shiftDay(isoDay: string, days: number): string {
  const date = new Date(`${isoDay}T00:00:00.000Z`);
  if (!Number.isFinite(date.getTime())) throw new Error('Invalid calendar date');
  date.setUTCDate(date.getUTCDate() + days);
  return date.toISOString().slice(0, 10);
}

export function validDay(day: string): boolean {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(day)) return false;
  const date = new Date(`${day}T00:00:00.000Z`);
  return Number.isFinite(date.getTime()) && date.toISOString().slice(0, 10) === day;
}

/** Calendar availability is based on the WIB day, not the device's local timezone. */
export function canSelectDay(day: string, today = jakartaDay()): boolean {
  return validDay(day) && day >= today;
}

/** A past month has no selectable days; the current month starts at today. */
export function selectableMonthRange(year: number, month: number, today = jakartaDay()): { start: string; end: string } | null {
  const first = new Date(Date.UTC(year, month, 1)).toISOString().slice(0, 10);
  const end = new Date(Date.UTC(year, month + 1, 0)).toISOString().slice(0, 10);
  if (end < today) return null;
  return { start: first < today ? today : first, end };
}

export function jakartaMidnightUtc(day: string): string {
  if (!validDay(day)) throw new Error('Invalid calendar date');
  return new Date(`${day}T00:00:00+07:00`).toISOString();
}

export function dateBounds(date: DateFilter = 'any', now = new Date()): { from: string; before: string } | null {
  if (date === 'any') return null;
  const today = jakartaDay(now);
  if (date === 'week') return {
    from: now.toISOString(), before: new Date(now.getTime() + 7 * 86400000).toISOString(),
  };
  if (date === 'today' || date === 'tomorrow') {
    const day = date === 'today' ? today : shiftDay(today, 1);
    return { from: jakartaMidnightUtc(day), before: jakartaMidnightUtc(shiftDay(day, 1)) };
  }
  if (date === 'weekend') {
    const weekday = new Date(`${today}T00:00:00.000Z`).getUTCDay();
    // Monday–Friday: upcoming Saturday/Sunday; Saturday: this weekend; Sunday: today only.
    const start = weekday === 0 ? today : shiftDay(today, (6 - weekday + 7) % 7);
    const days = weekday === 0 ? 1 : 2;
    return { from: jakartaMidnightUtc(start), before: jakartaMidnightUtc(shiftDay(start, days)) };
  }
  if (!validDay(date.start) || !validDay(date.end) || date.start > date.end) {
    throw new Error('Invalid custom date range');
  }
  return { from: jakartaMidnightUtc(date.start), before: jakartaMidnightUtc(shiftDay(date.end, 1)) };
}

export function displayDay(day: string): string {
  if (!validDay(day)) return day;
  return new Intl.DateTimeFormat('en-GB', {
    timeZone: 'UTC', day: 'numeric', month: 'short', year: 'numeric',
  }).format(new Date(`${day}T00:00:00.000Z`));
}

export function dateLabel(date: DateFilter): string {
  if (date === 'any') return 'Any date';
  if (date === 'today') return 'Today';
  if (date === 'tomorrow') return 'Tomorrow';
  if (date === 'week') return 'Next 7 days';
  if (date === 'weekend') return 'This weekend';
  return date.start === date.end ? displayDay(date.start) : `${displayDay(date.start)} – ${displayDay(date.end)}`;
}

export function calendarDays(year: number, month: number): (string | null)[] {
  // month is zero-based; Monday is the first weekday in the visual grid.
  const first = new Date(Date.UTC(year, month, 1));
  const offset = (first.getUTCDay() + 6) % 7;
  const count = new Date(Date.UTC(year, month + 1, 0)).getUTCDate();
  const cells = Math.ceil((offset + count) / 7) * 7;
  return Array.from({ length: cells }, (_, i) => {
    const day = i - offset + 1;
    return day < 1 || day > count ? null : `${year}-${String(month + 1).padStart(2, '0')}-${String(day).padStart(2, '0')}`;
  });
}

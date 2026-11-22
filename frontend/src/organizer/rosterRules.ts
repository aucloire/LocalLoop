/** Eligibility is derived from server-provided registration and attendance state. */
export type RosterStatus = 'confirmed' | 'waitlisted' | 'cancelled';
export type CheckInState = { status: RosterStatus; checked_in_at: string | null };

export function canCheckIn(item: CheckInState, eventStatus: 'draft' | 'published' | 'cancelled'): boolean {
  return eventStatus === 'published' && item.status === 'confirmed' && item.checked_in_at === null;
}

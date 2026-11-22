export const eventCategories = [
  'Workshop', 'Seminar', 'Sports', 'Community', 'Music', 'Outdoors', 'Social',
  'Arts & Culture', 'Education', 'Technology', 'Health & Wellness',
  'Food & Drink', 'Volunteering', 'Networking',
] as const;

export function isEventCategory(value: string): boolean {
  return eventCategories.some(category => category === value);
}

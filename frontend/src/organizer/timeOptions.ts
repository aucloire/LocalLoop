export const hourOptions = Array.from({ length: 24 }, (_, hour) => String(hour).padStart(2, '0'));
export const minuteOptions = Array.from({ length: 12 }, (_, index) => String(index * 5).padStart(2, '0'));

export function selectableMinutes(value: string): string[] {
  const match = /^([01]\d|2[0-3]):([0-5]\d)$/.exec(value);
  const selected = match?.[2];
  return selected && !minuteOptions.includes(selected)
    ? [...minuteOptions, selected].sort()
    : minuteOptions;
}

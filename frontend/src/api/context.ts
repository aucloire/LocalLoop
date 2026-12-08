import { ApiError, request } from './client.ts';

export type Coordinates = { lat: number; lon: number };
export type Facility = { id: string; name: string; type: string; address: string; location: Coordinates | null;
  status: 'open' | 'closed'; detail_url: string | null; updated_at: string };
export type FacilityPage = { items: Facility[]; next_cursor: string | null };
export type Slot = { unit_id: string; start: string; end: string; status: 'available' | 'full' | 'closed'; remaining_capacity: number | null };
export type Availability = { facility_id: string; slots: Slot[]; updated_at: string };
export type Caution = 'good' | 'moderate' | 'caution' | 'high_caution';
export type Indicator = { type: string; value: number | null; unit: string; status: 'available' | 'unavailable' };
export type Assessment = { generated_at: string; data_status: 'available' | 'partial' | 'unavailable'; periods: {
  start: string; end: string; assessment_status: 'available' | 'insufficient_data'; caution_level: Caution | null; indicators: Indicator[];
}[] };
export type Recommendation = { generated_at: string; status: 'available' | 'insufficient_data'; recommended_period: {
  start: string; end: string; caution_level: Caution;
} | null; reasons: string[]; message?: string | null };
export type ContextResult<T> = { status: 'available' | 'insufficient_data' | 'not_applicable' | 'unavailable';
  source: 'courtslot' | 'aeriva' | 'geoapify'; cached: boolean; reason?: string; retry_after_seconds?: number; data: T | null };
export type GeocodedPlace = Coordinates & { label: string; result_type: 'amenity' | 'building' | 'street'; confidence: number };
export type GeocodedPlaces = { items: GeocodedPlace[]; attribution: { label: string; url: string }[] };
export type Window = { start: string; end: string };
export type FacilityFilters = { city?: string; type?: string; cursor?: string };

function invalid(): never { throw new Error('The planning service returned unexpected data. Please try again.'); }
function object(value: unknown): Record<string, unknown> {
  return value !== null && typeof value === 'object' && !Array.isArray(value) ? value as Record<string, unknown> : invalid();
}
function string(value: unknown): string { return typeof value === 'string' ? value : invalid(); }
function number(value: unknown): number { return typeof value === 'number' && Number.isFinite(value) ? value : invalid(); }
function nullable<T>(value: unknown, parse: (value: unknown) => T): T | null { return value === null ? null : parse(value); }
function oneOf<T extends string>(value: unknown, options: readonly T[]): T { return options.includes(value as T) ? value as T : invalid(); }
function array<T>(value: unknown, parse: (value: unknown) => T): T[] { return Array.isArray(value) ? value.map(parse) : invalid(); }
function instant(value: unknown): string {
  const result = string(value);
  return /(?:Z|[+-]\d\d:\d\d)$/.test(result) && Number.isFinite(Date.parse(result)) ? result : invalid();
}
function period(value: Record<string, unknown>): Window {
  const start = instant(value.start), end = instant(value.end);
  return Date.parse(start) < Date.parse(end) ? { start, end } : invalid();
}
function caution(value: unknown): Caution { return oneOf(value, ['good', 'moderate', 'caution', 'high_caution']); }
function coordinates(value: unknown): Coordinates {
  const data = object(value), lat = number(data.lat), lon = number(data.lon);
  return Math.abs(lat) <= 90 && Math.abs(lon) <= 180 ? { lat, lon } : invalid();
}
function facility(value: unknown): Facility {
  const data = object(value), id = string(data.id);
  if (!/^[A-Za-z0-9_-][A-Za-z0-9_.-]{0,127}$/.test(id)) return invalid();
  return { id, name: string(data.name), type: string(data.type), address: string(data.address), location: nullable(data.location, coordinates),
    status: oneOf(data.status, ['open', 'closed']), detail_url: nullable(data.detail_url, string), updated_at: instant(data.updated_at) };
}
function page(value: unknown): FacilityPage {
  const data = object(value);
  return { items: array(data.items, facility), next_cursor: nullable(data.next_cursor, string) };
}
function availability(value: unknown): Availability {
  const data = object(value);
  return { facility_id: string(data.facility_id), updated_at: instant(data.updated_at), slots: array(data.slots, raw => {
    const slot = object(raw), range = period(slot), capacity = nullable(slot.remaining_capacity, number);
    if (Date.parse(range.end) - Date.parse(range.start) !== 3600000 || (capacity !== null && (!Number.isInteger(capacity) || capacity < 0))) return invalid();
    return { ...range, unit_id: string(slot.unit_id), status: oneOf(slot.status, ['available', 'full', 'closed']), remaining_capacity: capacity };
  }) };
}
function assessment(value: unknown): Assessment {
  const data = object(value);
  return { generated_at: instant(data.generated_at), data_status: oneOf(data.data_status, ['available', 'partial', 'unavailable']),
    periods: array(data.periods, raw => {
      const item = object(raw), status = oneOf(item.assessment_status, ['available', 'insufficient_data']);
      const level = nullable(item.caution_level, caution);
      if ((status === 'available') !== (level !== null)) return invalid();
      return { ...period(item), assessment_status: status, caution_level: level, indicators: array(item.indicators, rawIndicator => {
        const i = object(rawIndicator), status = oneOf(i.status, ['available', 'unavailable']), reading = nullable(i.value, number);
        if ((status === 'available') !== (reading !== null)) return invalid();
        return { type: string(i.type), value: reading, unit: string(i.unit), status };
      }) };
    }) };
}
function recommendation(value: unknown): Recommendation {
  const data = object(value), status = oneOf(data.status, ['available', 'insufficient_data']);
  const recommended = nullable(data.recommended_period, value => {
    const item = object(value); return { ...period(item), caution_level: caution(item.caution_level) };
  });
  if ((status === 'available') !== (recommended !== null)) return invalid();
  return { generated_at: instant(data.generated_at), status, recommended_period: recommended, reasons: array(data.reasons, string),
    message: data.message == null ? null : string(data.message) };
}

export function contextBaseUrl(): string {
  const configured = process.env.EXPO_PUBLIC_INTEGRATION_API_URL?.trim().replace(/\/+$/, '');
  const match = configured?.match(/^https?:\/\/(?:\[[0-9a-f:.]+\]|[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?)(?::([0-9]{1,5}))?$/i);
  if (!configured || !match || (match[1] && (Number(match[1]) < 1 || Number(match[1]) > 65535))) {
    throw new Error('Set EXPO_PUBLIC_INTEGRATION_API_URL in frontend/.env to the planning service base URL.');
  }
  return configured;
}

async function get<T>(path: string, token: string, source: ContextResult<T>['source'], parse: (value: unknown) => T,
  params: Record<string, string | number | undefined> = {}, fetchImpl: typeof fetch = fetch): Promise<ContextResult<T>> {
  if (!token) throw new ApiError(401, 'UNAUTHORIZED', 'Sign in to use contextual planning.');
  const query = Object.entries(params).filter(([,v]) => v !== undefined && v !== '').map(([k,v]) => `${encodeURIComponent(k)}=${encodeURIComponent(String(v))}`).join('&');
  const raw = object(await request<unknown>(`/api/context${path}${query ? `?${query}` : ''}`, { token, baseUrl: contextBaseUrl(), timeoutMs: 12000 }, fetchImpl));
  return parseResult(raw, source, parse);
}
function parseResult<T>(raw: Record<string, unknown>, source: ContextResult<T>['source'], parse: (value: unknown) => T): ContextResult<T> {
  const status = oneOf(raw.status, ['available', 'insufficient_data', 'not_applicable', 'unavailable']);
  if (raw.source !== source || typeof raw.cached !== 'boolean') return invalid();
  if ((status === 'available' && raw.data == null) || ((status === 'unavailable' || status === 'not_applicable') && raw.data !== null)) return invalid();
  return { status, source, cached: raw.cached, reason: raw.reason === undefined ? undefined : string(raw.reason),
    retry_after_seconds: typeof raw.retry_after_seconds === 'number' && Number.isSafeInteger(raw.retry_after_seconds) && raw.retry_after_seconds >= 0 ? raw.retry_after_seconds : undefined,
    data: raw.data === null ? null : parse(raw.data) };
}
export const findFacilities = (filters: FacilityFilters, token: string, fetchImpl?: typeof fetch) =>
  get('/facilities', token, 'courtslot', page, { ...filters, limit: 20 }, fetchImpl);
export const getFacility = (id: string, token: string, fetchImpl?: typeof fetch) =>
  get(`/facilities/${encodeURIComponent(id)}`, token, 'courtslot', raw => {
    const result = facility(raw); return result.id === id ? result : invalid();
  }, {}, fetchImpl);
export const getAvailability = (id: string, window: Window, token: string, fetchImpl?: typeof fetch) =>
  get(`/facilities/${encodeURIComponent(id)}/availability`, token, 'courtslot', raw => {
    const result = availability(raw); return result.facility_id === id && result.slots.every(s => Date.parse(s.start) >= Date.parse(window.start) && Date.parse(s.end) <= Date.parse(window.end)) ? result : invalid();
  }, window, fetchImpl);
export const getPlanningAssessment = (point: Coordinates, window: Window, token: string, fetchImpl?: typeof fetch) =>
  get('/planning/environment/assessment', token, 'aeriva', assessment, { ...point, ...window }, fetchImpl);
export const getPlanningRecommendation = (point: Coordinates, window: Window, token: string, fetchImpl?: typeof fetch) =>
  get('/planning/environment/recommendations', token, 'aeriva', recommendation, { ...point, ...window }, fetchImpl);
export const getEventAssessment = (id: number, token: string, fetchImpl?: typeof fetch) =>
  get(`/events/${id}/assessment`, token, 'aeriva', assessment, {}, fetchImpl);
export const getEventRecommendation = (id: number, token: string, fetchImpl?: typeof fetch) =>
  get(`/events/${id}/recommendations`, token, 'aeriva', recommendation, {}, fetchImpl);

function geocodedPlaces(value: unknown): GeocodedPlaces {
  const data = object(value);
  const items = array(data.items, raw => {
    const place = object(raw), label = string(place.label), confidence = number(place.confidence);
    if (!label.trim() || label.length > 240 || confidence < 0 || confidence > 1) return invalid();
    return { ...coordinates(place), label, confidence, result_type: oneOf(place.result_type, ['amenity', 'building', 'street']) };
  });
  if (items.length > 5) return invalid();
  const attribution = array(data.attribution, raw => {
    const item = object(raw), label = string(item.label), url = string(item.url);
    if (!['https://www.geoapify.com/', 'https://www.openstreetmap.org/copyright'].includes(url)) return invalid();
    return { label, url };
  });
  if (!attribution.some(a => a.url === 'https://www.geoapify.com/') || !attribution.some(a => a.url === 'https://www.openstreetmap.org/copyright')) return invalid();
  return { items, attribution };
}
export async function searchLocation(query: string, token: string, fetchImpl: typeof fetch = fetch): Promise<ContextResult<GeocodedPlaces>> {
  if (!token) throw new ApiError(401, 'UNAUTHORIZED', 'Sign in to use contextual planning.');
  const normalized = query.trim().replace(/\s+/g, ' ');
  if (normalized.length < 3 || normalized.length > 240) throw new Error('Enter a venue name or address (3–240 characters).');
  const raw = object(await request<unknown>('/api/context/planning/geocode', {
    method: 'POST', body: { query: normalized }, token, baseUrl: contextBaseUrl(), timeoutMs: 12000,
  }, fetchImpl));
  return parseResult(raw, 'geoapify', geocodedPlaces);
}

export function contextMessage(result: Pick<ContextResult<unknown>, 'status' | 'reason' | 'retry_after_seconds' | 'source'>): string {
  const name = result.source === 'aeriva' ? 'Aeriva' : result.source === 'geoapify' ? 'Location search' : 'CourtSlot';
  if (result.reason === 'forecast_out_of_range') return 'This date is outside the available forecast window. Check closer to the event.';
  if (result.reason?.endsWith('_rate_limited')) return `${name} is busy. Try again${result.retry_after_seconds ? ` in ${result.retry_after_seconds} seconds` : ' later'}.`;
  if (result.status === 'not_applicable') return 'Environmental guidance is not applicable to this event.';
  if (result.status === 'insufficient_data') return 'There is not enough data to provide reliable guidance.';
  return `${name} is temporarily unavailable. You can continue without this information.`;
}
export function contextError(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.status === 401) return 'Your session has expired. Sign in again to use planning.';
    if (error.status === 403) return 'This planning feature requires an organizer account.';
    if (error.status === 429) return `Too many requests. Try again${error.retryAfter ? ` in ${error.retryAfter} seconds` : ' later'}.`;
    if (error.status === 404) return 'This information is no longer available.';
    if (error.status === 400 || error.status === 422) return 'Review your location and event schedule.';
    return 'The planning service is temporarily unavailable. You can continue editing.';
  }
  return error instanceof Error ? error.message : 'Planning is temporarily unavailable.';
}

import test from 'node:test';
import assert from 'node:assert/strict';
import { contextBaseUrl, contextMessage, findFacilities, getAvailability, getFacility,
  getPlanningAssessment, getPlanningRecommendation, getEventAssessment, searchLocation } from '../src/api/context.ts';
import { emptyForm, formFromEvent, toEventPayload, parseCoordinates, updateFormField, venuePayload, validateForm, applyResolvedVenue } from '../src/organizer/eventForm.ts';

process.env.EXPO_PUBLIC_API_URL = 'http://127.0.0.1:8765';
process.env.EXPO_PUBLIC_INTEGRATION_API_URL = 'http://127.0.0.1:8780/';
const point = { lat: -6.9175, lon: 107.6191 };
const range = { start: '2030-01-15T09:00:00+07:00', end: '2030-01-15T12:00:00+07:00' };
const facility = { id: 'fac-test', name: 'Taman', type: 'park', address: 'Bandung', location: point,
  status: 'open', detail_url: null, updated_at: '2030-01-14T01:00:00Z' };
const envelope = (source, data, extra = {}) => ({ status: 'available', source, cached: false, data, ...extra });
const reply = (value, status = 200) => async () => new Response(JSON.stringify(value), { status });
const selectedForm = { ...emptyForm, title: 'Community activity', location: 'Taman — Bandung', day: '2030-01-15',
  startTime: '09:00', endTime: '12:00', latitude: '-6.9175', longitude: '107.6191', venueType: 'outdoor', facilityId: 'fac-test' };

test('uses a separate configurable integration origin and only the existing user token', async () => {
  const result = await findFacilities({ city: 'Bandung & nearby', type: 'park', cursor: 'opaque+' }, 'user-token', async (url, options) => {
    const uri = new URL(url);
    assert.equal(uri.origin, 'http://127.0.0.1:8780');
    assert.equal(uri.pathname, '/api/context/facilities');
    assert.equal(uri.searchParams.get('city'), 'Bandung & nearby');
    assert.equal(uri.searchParams.get('cursor'), 'opaque+');
    assert.equal(uri.searchParams.get('limit'), '20');
    assert.equal(options.headers.Authorization, 'Bearer user-token');
    assert.equal(options.headers['X-API-Key'], undefined);
    return new Response(JSON.stringify(envelope('courtslot', { items: [facility], next_cursor: null })));
  });
  assert.deepEqual(result.data.items[0], facility);
});
test('invalid origin and missing login fail before calling fetch', async () => {
  const previous = process.env.EXPO_PUBLIC_INTEGRATION_API_URL;
  try {
    for (const bad of ['https://user:pass@host.test', 'https://host.test/path', 'file:///tmp', 'https://host.test?x=1']) {
      process.env.EXPO_PUBLIC_INTEGRATION_API_URL = bad;
      assert.throws(contextBaseUrl, /planning service base URL/);
    }
    process.env.EXPO_PUBLIC_INTEGRATION_API_URL = previous;
    await assert.rejects(findFacilities({}, '', async () => assert.fail('No network expected')), /Sign in/);
  } finally { process.env.EXPO_PUBLIC_INTEGRATION_API_URL = previous; }
});
test('facility absence and partner failure are separate states', async () => {
  const empty = await findFacilities({}, 'token', reply(envelope('courtslot', { items: [], next_cursor: null })));
  assert.deepEqual(empty.data.items, []);
  const down = await findFacilities({}, 'token', reply(envelope('courtslot', null, { status: 'unavailable', reason: 'courtslot_key_not_configured' })));
  assert.equal(down.data, null);
  assert.match(contextMessage(down), /temporarily unavailable/);
});
test('facility detail must match the requested ID', async () => {
  assert.equal((await getFacility(facility.id, 'token', reply(envelope('courtslot', facility)))).data.id, facility.id);
  await assert.rejects(getFacility('other', 'token', reply(envelope('courtslot', facility))), /unexpected data/);
});
test('availability keeps individual unit slots and rejects mismatched or out-of-window data', async () => {
  const data = { facility_id: facility.id, updated_at: facility.updated_at, slots: [{ unit_id: 'unit-1',
    start: range.start, end: '2030-01-15T10:00:00+07:00', status: 'available', remaining_capacity: 1 }] };
  const result = await getAvailability(facility.id, range, 'token', reply(envelope('courtslot', data)));
  assert.equal(result.data.slots.length, 1);
  assert.equal(result.data.slots[0].remaining_capacity, 1);
  await assert.rejects(getAvailability('wrong', range, 'token', reply(envelope('courtslot', data))), /unexpected data/);
  await assert.rejects(getAvailability(facility.id, { ...range, start: range.end }, 'token', reply(envelope('courtslot', data))), /unexpected data/);
});
test('assessment preserves incomplete readings and timezone offsets', async () => {
  const assessment = { generated_at: facility.updated_at, data_status: 'partial', periods: [{ ...range,
    assessment_status: 'insufficient_data', caution_level: null, indicators: [{ type: 'uv_index', value: null, unit: 'index', status: 'unavailable' }] }] };
  const result = await getPlanningAssessment(point, range, 'token', async (url) => {
    const parsed = new URL(url);
    assert.equal(parsed.searchParams.get('start'), range.start);
    assert.equal(parsed.searchParams.get('lat'), String(point.lat));
    return new Response(JSON.stringify(envelope('aeriva', assessment, { status: 'insufficient_data' })));
  });
  assert.equal(result.data.periods[0].indicators[0].value, null);
  assert.equal(result.data.periods[0].caution_level, null);
});
test('recommendations are advisory and out-of-range data remains unavailable', async () => {
  const result = await getPlanningRecommendation(point, range, 'token', reply(envelope('aeriva', {
    generated_at: facility.updated_at, status: 'available', recommended_period: { ...range, caution_level: 'moderate' }, reasons: ['Lower UV']
  })));
  assert.equal(result.data.recommended_period.caution_level, 'moderate');
  const future = await getEventAssessment(42, 'token', reply(envelope('aeriva', null, { status: 'insufficient_data', reason: 'forecast_out_of_range' })));
  assert.match(contextMessage(future), /forecast window/);
});
test('malformed success is never presented as valid data', async () => {
  await assert.rejects(findFacilities({}, 'token', reply(envelope('courtslot', null))), /unexpected data/);
  await assert.rejects(findFacilities({}, 'token', reply(envelope('aeriva', { items: [], next_cursor: null }))), /unexpected data/);
});
test('selected venue metadata persists through the event payload and unrelated changes', () => {
  const updated = updateFormField(selectedForm, 'title', 'New title');
  assert.deepEqual(venuePayload(updated), { location: selectedForm.location, latitude: point.lat, longitude: point.lon,
    venue_type: 'outdoor', courtslot_facility_id: facility.id });
  assert.equal(toEventPayload(updated).courtslot_facility_id, facility.id);
});
test('manual location edit, manual coordinate edit and online format detach stale facility metadata', () => {
  const moved = updateFormField(selectedForm, 'location', 'Another location');
  assert.deepEqual(venuePayload(moved), { location: 'Another location', latitude: null, longitude: null, venue_type: null, courtslot_facility_id: null });
  assert.equal(updateFormField(selectedForm, 'latitude', '-7').facilityId, null);
  assert.equal(toEventPayload(updateFormField(selectedForm, 'format', 'online')).courtslot_facility_id, null);
  assert.equal(venuePayload(updateFormField(selectedForm, 'format', 'online')).latitude, null);
});
test('clearing a selected venue detaches all location metadata without changing the schedule', () => {
  const cleared = updateFormField(selectedForm, 'location', '');
  assert.deepEqual(venuePayload(cleared), { location: null, latitude: null, longitude: null, venue_type: null, courtslot_facility_id: null });
  assert.equal(cleared.day, selectedForm.day);
  assert.equal(cleared.startTime, selectedForm.startTime);
  assert.equal(cleared.title, selectedForm.title);
  assert.match(validateForm(cleared, 2, '2026-12-08'), /enter a location/i);
});
test('coordinates require a valid complete pair and preserve zero', () => {
  assert.deepEqual(parseCoordinates('0', '0'), { lat: 0, lon: 0 });
  assert.equal(parseCoordinates('', ''), null);
  for (const pair of [['1', ''], ['91', '1'], ['1', '181'], ['0x10', '1'], ['NaN', '1']]) assert.throws(() => parseCoordinates(...pair));
  assert.match(validateForm({ ...selectedForm, longitude: '' }, 2, '2026-12-08'), /both valid coordinates/);
});
test('draft reload retains a facility association and zero coordinates', () => {
  const form = formFromEvent({ title: 'Test', capacity: 5, event_format: 'in_person', starts_at: range.start, ends_at: range.end,
    location: 'Equator', latitude: 0, longitude: 0, venue_type: 'unknown', courtslot_facility_id: 'facility-zero' });
  assert.equal(form.latitude, '0'); assert.equal(form.longitude, '0'); assert.equal(form.facilityId, 'facility-zero');
});

const geoData = { items: [{ label: 'Jalan Ganesha, Bandung', ...point, result_type: 'street', confidence: 0.9 }],
  attribution: [{ label: 'Powered by Geoapify', url: 'https://www.geoapify.com/' },
    { label: '© OpenStreetMap contributors', url: 'https://www.openstreetmap.org/copyright' }] };
test('geocoding sends only the address and user token to LocalLoop integration', async () => {
  const result = await searchLocation('  Jalan Ganesha,  Bandung ', 'user-token', async (url, options) => {
    assert.equal(url, 'http://127.0.0.1:8780/api/context/planning/geocode');
    assert.equal(options.method, 'POST');
    assert.deepEqual(JSON.parse(options.body), { query: 'Jalan Ganesha, Bandung' });
    assert.equal(options.headers.Authorization, 'Bearer user-token');
    assert.equal(options.headers['X-API-Key'], undefined);
    return new Response(JSON.stringify(envelope('geoapify', geoData)));
  });
  assert.deepEqual(result.data, geoData);
});
test('geocoding rejects short queries, malformed coordinates, broad matches and unknown attribution URLs', async () => {
  await assert.rejects(searchLocation('ab', 'token', async () => assert.fail('No request expected')), /3–240/);
  for (const place of [{ ...geoData.items[0], lat: 91 }, { ...geoData.items[0], result_type: 'city' }, { ...geoData.items[0], confidence: 2 }]) {
    await assert.rejects(searchLocation('Bandung', 'token', reply(envelope('geoapify', { ...geoData, items: [place] }))), /unexpected data/);
  }
  await assert.rejects(searchLocation('Bandung', 'token', reply(envelope('geoapify', { ...geoData, attribution: [{label: 'Unknown', url: 'https://example.com/'}] }))), /unexpected data/);
});
test('empty geocoding search and unavailable provider remain distinct', async () => {
  const empty = await searchLocation('Bandung', 'token', reply(envelope('geoapify', { ...geoData, items: [] })));
  assert.deepEqual(empty.data.items, []);
  const down = await searchLocation('Bandung', 'token', reply(envelope('geoapify', null, { status: 'unavailable', reason: 'geocoding_key_not_configured' })));
  assert.equal(down.data, null);
  assert.match(contextMessage(down), /Location search is temporarily unavailable/);
});
test('explicit geocoded selection is independent of CourtSlot and keeps unrelated form data', () => {
  const updated = applyResolvedVenue(selectedForm, geoData.items[0].label, point);
  assert.equal(updated.title, selectedForm.title);
  assert.equal(updated.startTime, selectedForm.startTime);
  assert.equal(updated.facilityId, null);
  assert.equal(updated.venueType, null);
  assert.equal(toEventPayload(updated).latitude, point.lat);
  assert.equal(toEventPayload(updated).location, geoData.items[0].label);
  assert.equal(toEventPayload(updateFormField(updated, 'location', 'Another venue')).latitude, null);
});
test('CourtSlot selection handles missing coordinates and does not infer venue classification', () => {
  const updated = applyResolvedVenue(selectedForm, 'Library', null, 'library-1');
  assert.equal(updated.facilityId, 'library-1');
  assert.equal(updated.latitude, '');
  assert.equal(updated.longitude, '');
  assert.equal(updated.venueType, null);
  assert.equal(toEventPayload(updated).courtslot_facility_id, 'library-1');
  const online = updateFormField(selectedForm, 'format', 'online');
  assert.deepEqual(applyResolvedVenue(online, 'Library', point, 'library-1'), online);
});

import React, { useEffect, useRef, useState, type ReactNode } from 'react';
import Ionicons from '@expo/vector-icons/Ionicons';
import { Keyboard, Linking, Modal, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { contextError, contextMessage, findFacilities, getAvailability, getFacility, getPlanningAssessment,
  getPlanningRecommendation, searchLocation, type Assessment, type Availability, type ContextResult, type Coordinates,
  type Facility, type GeocodedPlaces, type Recommendation, type Window } from '../api/context';
import { theme } from '../theme';
import { BrandHeader } from '../ui/Elements';
import { ActionButton, Loading, OrganizerShell } from './Components';
import { applyResolvedVenue, parseCoordinates, toWibIso, type EventForm } from './eventForm';

const facilityTypes = [{ value: '', label: 'All facilities' }, { value: 'park', label: 'Park' },
  { value: 'sports_field', label: 'Sports field' }, { value: 'library', label: 'Library' }];
const venueTypes = [{ value: 'unknown', label: 'Not specified' }, { value: 'indoor', label: 'Indoor' },
  { value: 'outdoor', label: 'Outdoor' }, { value: 'mixed', label: 'Mixed' }] as const;
const cautionLabels = { good: 'Good', moderate: 'Moderate', caution: 'Caution', high_caution: 'High caution' };
const indicatorLabels: Record<string, string> = { us_aqi: 'Air quality (US AQI)', apparent_temperature: 'Feels like',
  temperature: 'Temperature', precipitation_probability: 'Rain probability', uv_index: 'UV index' };
const attribution = [{ label: 'Powered by Geoapify', url: 'https://www.geoapify.com/' },
  { label: '© OpenStreetMap contributors', url: 'https://www.openstreetmap.org/copyright' }];
type Failure = { message: string; retry(): void };
type Fail = (failure: Failure) => void;

function wib(value: string, date = false): string {
  return new Intl.DateTimeFormat('en-GB', { timeZone: 'Asia/Jakarta',
    ...(date ? { day: 'numeric', month: 'short' } : {}), hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }).format(new Date(value));
}
function schedule(form: EventForm): Window | null {
  try {
    const start = toWibIso(form.day, form.startTime), end = toWibIso(form.day, form.endTime);
    return Date.parse(start) < Date.parse(end) && Date.parse(start) > Date.now() ? { start, end } : null;
  } catch { return null; }
}
function useOperation(fail: Fail) {
  const active = useRef(true), pending = useRef(false);
  const [busy, setBusy] = useState(false);
  useEffect(() => { active.current = true; return () => { active.current = false; }; }, []);
  async function run<T>(load: () => Promise<ContextResult<T>>, accept: (value: ContextResult<T>) => void) {
    if (pending.current || !active.current) return;
    pending.current = true; setBusy(true);
    const retry = () => { void run(load, accept); };
    try {
      const value = await load();
      if (!active.current) return;
      if (value.status === 'unavailable') fail({ message: contextMessage(value), retry });
      else accept(value);
    } catch (error) { if (active.current) fail({ message: contextError(error), retry }); }
    finally { pending.current = false; if (active.current) setBusy(false); }
  }
  return { busy, run };
}
function Row({ title, description, onPress, disabled, selected }: {
  title: string; description: string; onPress?(): void; disabled?: boolean; selected?: boolean;
}) {
  const content = <><Text style={styles.rowTitle}>{title}</Text><Text style={styles.caption}>{description}</Text></>;
  return onPress ? <Pressable accessibilityRole="button" accessibilityState={{ disabled, selected }} disabled={disabled} onPress={onPress}
    style={({ pressed }) => [styles.row, selected && styles.selected, pressed && styles.pressed]}>{content}</Pressable>
    : <View style={styles.row}>{content}</View>;
}
function FieldChoice({ label, value, onPress, disabled }: { label: string; value: string; onPress(): void; disabled?: boolean }) {
  return <Pressable accessibilityRole="button" accessibilityLabel={`${label}: ${value}`} disabled={disabled} onPress={onPress}
    accessibilityState={{ disabled }} style={({ pressed }) => [styles.field, pressed && styles.pressed, disabled && styles.fieldDisabled]}>
      <Text style={styles.fieldLabel}>{label}</Text>
      <View style={styles.fieldRow}><Text style={[styles.fieldValue, styles.flex]}>{value}</Text>
        <Ionicons name="chevron-down" size={19} color={disabled ? theme.muted : theme.blue}/></View>
    </Pressable>;
}
function PlanningSheet({ title, subtitle, onClose, children }: {
  title: string; subtitle?: string; onClose(): void; children: ReactNode;
}) {
  const insets = useSafeAreaInsets();
  return <Modal visible transparent animationType="slide" onRequestClose={onClose}>
    <View style={styles.backdrop}>
      <Pressable style={StyleSheet.absoluteFill} onPress={onClose} accessibilityRole="button" accessibilityLabel={`Close ${title}`}/>
      <View style={[styles.sheet, { paddingBottom: Math.max(16, insets.bottom) }]} accessibilityViewIsModal>
        <View style={styles.handle}/>
        <View style={styles.sheetHeading}><Text style={[styles.sheetTitle, styles.flex]}>{title}</Text>
          <Pressable accessibilityRole="button" accessibilityLabel="Close" onPress={onClose} style={styles.closeButton}>
            <Ionicons name="close" size={22} color={theme.blue}/>
          </Pressable>
        </View>
        {subtitle ? <Text style={styles.caption}>{subtitle}</Text> : null}
        <ScrollView style={styles.sheetList} contentContainerStyle={styles.sheetContent} keyboardShouldPersistTaps="handled">
          {children}
        </ScrollView>
      </View>
    </View>
  </Modal>;
}
function SheetOption({ title, description, selected, onPress }: {
  title: string; description?: string; selected?: boolean; onPress(): void;
}) {
  return <Pressable accessibilityRole="button" accessibilityState={selected === undefined ? undefined : { selected }}
    onPress={onPress} style={({ pressed }) => [styles.option, selected && styles.selected, pressed && styles.pressed]}>
    {selected === undefined ? <Ionicons name="location-outline" size={20} color={theme.blue}/> : null}
    <View style={[styles.flex, styles.optionText]}><Text style={styles.optionTitle}>{title}</Text>
      {description ? <Text style={styles.caption}>{description}</Text> : null}</View>
    {selected === undefined ? <Ionicons name="chevron-forward" size={18} color={theme.blue}/>
      : selected ? <Ionicons name="checkmark" size={19} color={theme.blue}/> : null}
  </Pressable>;
}
function Notice({ title, children, tint = 'white', large = false }: { title: string; children: ReactNode; tint?: 'white' | 'blue' | 'yellow'; large?: boolean }) {
  return <View style={[styles.notice, tint === 'blue' && styles.selected, tint === 'yellow' && styles.yellow]}>
    <Text style={large ? styles.cardTitle : styles.noticeTitle}>{title}</Text><Text style={styles.body}>{children}</Text>
  </View>;
}
function Attribution({ entries = attribution }: { entries?: typeof attribution }) {
  return <View style={styles.attribution}>{entries.map(item => <Pressable key={item.url} accessibilityRole="link"
    onPress={() => { void Linking.openURL(item.url).catch(() => undefined); }}><Text style={styles.credit}>{item.label}</Text></Pressable>)}</View>;
}
function LocationLookup({ query, token, disabled, onSelect, fail, onBusy }: {
  query: string; token: string; disabled: boolean; onSelect(label: string, point: Coordinates): void; fail: Fail; onBusy(value: boolean): void;
}) {
  const [result, setResult] = useState<GeocodedPlaces | null>(null);
  const op = useOperation(fail);
  useEffect(() => { onBusy(op.busy); return () => onBusy(false); }, [op.busy, onBusy]);
  const search = () => { Keyboard.dismiss(); setResult(null); void op.run(() => searchLocation(query, token), value => setResult(value.data)); };
  return <>
    <ActionButton label="Find this address" kind="secondary" busy={op.busy}
      disabled={disabled || query.trim().length < 3} onPress={search}/>
    {result && !disabled ? <PlanningSheet title="Select a location" subtitle="Choose the matching venue or keep the address you entered." onClose={() => setResult(null)}>
      {!result.items.length ? <Text style={styles.body}>No matching venue or street found. Try adding the city or keep your manual location.</Text> : null}
      {result.items.map(item => <SheetOption key={`${item.label}|${item.lat}|${item.lon}`} title={item.label}
        description={item.result_type === 'street' ? 'Approximate street location' : 'Venue or building'}
        onPress={() => { setResult(null); onSelect(item.label, item); }}/>) }
      <Attribution entries={result.attribution}/>
      <ActionButton label="Keep entered address" kind="secondary" onPress={() => setResult(null)}/>
    </PlanningSheet> : null}
  </>;
}
function FacilityPicker({ token, range, initialId, onSelect, fail }: { token: string; range: Window | null; initialId: string | null; onSelect(facility: Facility): void; fail: Fail }) {
  const [type, setType] = useState('');
  const [options, setOptions] = useState(false);
  const [items, setItems] = useState<Facility[]>([]);
  const [cursor, setCursor] = useState<string | null>(null);
  const [loaded, setLoaded] = useState(false);
  const [selected, setSelected] = useState<Facility | null>(null);
  const [availability, setAvailability] = useState<ContextResult<Availability> | null>(null);
  const [expanded, setExpanded] = useState(false);
  const op = useOperation(fail);
  const search = (nextType: string, more = false) => {
    if (!more) { setItems([]); setCursor(null); setLoaded(false); setSelected(null); setAvailability(null); }
    const nextCursor = more ? cursor ?? undefined : undefined;
    void op.run(() => findFacilities({ type: nextType, cursor: nextCursor }, token), result => {
      const data = result.data;
      if (!data) return;
      setItems(old => more ? [...old, ...data.items.filter(f => !old.some(x => x.id === f.id))] : data.items);
      setCursor(data.next_cursor); setLoaded(true);
    });
  };
  const inspect = (id: string) => {
    setSelected(null); setAvailability(null); setExpanded(false);
    void op.run(() => getFacility(id, token), result => setSelected(result.data));
  };
  useEffect(() => { if (initialId) inspect(initialId); else search(''); }, []);
  const check = () => {
    if (!selected || !range) return;
    setAvailability(null); setExpanded(false);
    void op.run(() => getAvailability(selected.id, range, token), setAvailability);
  };
  const slots = availability?.data?.slots ?? [];
  return <>
    <FieldChoice label="Facility type" value={facilityTypes.find(item => item.value === type)?.label ?? 'All facilities'} disabled={op.busy}
      onPress={() => setOptions(value => !value)}/>
    {options ? <View style={styles.group}>{facilityTypes.map(item => <Row key={item.value} title={item.label} description="Filter CourtSlot facilities"
      selected={type === item.value} onPress={() => { setType(item.value); setOptions(false); search(item.value); }}/>)}</View> : null}
    <View style={styles.group}>
      {op.busy ? <Loading/> : null}
      {loaded && !items.length ? <Row title="No facilities found" description="Try another facility type, or enter a manual venue."/> : null}
      {!loaded && selected && !op.busy ? <ActionButton label="Browse other facilities" kind="secondary" onPress={() => search(type)}/> : null}
      {items.filter(item => item.id !== selected?.id).map(item => <Row key={item.id} title={item.name} description={`${item.address}\n${item.status === 'open' ? 'Open' : 'Closed'} · ${item.type.replace(/_/g, ' ')}`}
        selected={selected?.id === item.id} disabled={op.busy} onPress={() => inspect(item.id)}/>)}
      {cursor ? <ActionButton label="Load more facilities" kind="secondary" disabled={op.busy} onPress={() => search(type, true)}/> : null}
      {selected ? <>
        <Row title={selected.name} description={`${selected.address}\n${selected.status === 'open' ? 'Open' : 'Closed'} · ${selected.type.replace(/_/g, ' ')}\nUpdated ${wib(selected.updated_at, true)} WIB${selected.location ? '' : ' · Location coordinates unavailable'}`}/>
        <Row title="Available slots" description={range ? 'Live availability is provided by CourtSlot · Tap to check' : 'Choose the event date and time first.'}
          onPress={range ? check : undefined} disabled={op.busy}/>
        {availability?.data ? <>
          <Text style={styles.caption}>{slots.filter(slot => slot.status === 'available').length} available of {slots.length} returned slots · Updated {wib(availability.data.updated_at, true)} WIB{availability.cached ? ' · Cached' : ''}</Text>
          {!slots.length ? <Text style={styles.caption}>No complete one-hour slots returned for this schedule.</Text> : null}
          {(expanded ? slots : slots.slice(0, 6)).map((slot, i) => <Row key={`${slot.unit_id}|${slot.start}|${i}`} title={`${wib(slot.start, true)}–${wib(slot.end)} WIB`}
            description={`${slot.unit_id} · ${slot.status}${slot.remaining_capacity === null ? '' : ` · ${slot.remaining_capacity} remaining`}`}/>)}
          {slots.length > 6 ? <ActionButton label={expanded ? 'Show fewer slots' : 'Show all slots'} kind="secondary" onPress={() => setExpanded(value => !value)}/> : null}
          <Text style={styles.caption}>Returned slots do not confirm availability for the entire event.</Text>
        </> : null}
      </> : <Row title="Available slots" description="Select a facility to check its availability."/>}
    </View>
    <Notice title="Important information" tint="blue">Available slots do not guarantee a booking. Complete reservations through CourtSlot.</Notice>
    <ActionButton label="Use as reference" disabled={!selected || selected.status !== 'open' || op.busy} onPress={() => { if (selected?.status === 'open') onSelect(selected); }}/>
  </>;
}
function AerivaAdvisory({ form, point, range, token, onBack, fail }: {
  form: EventForm; point: Coordinates; range: Window; token: string; onBack(): void; fail: Fail;
}) {
  const [result, setResult] = useState<ContextResult<Assessment> | null>(null);
  const [advice, setAdvice] = useState<ContextResult<Recommendation> | null>(null);
  const [expanded, setExpanded] = useState(false);
  const op = useOperation(fail);
  const check = () => { setResult(null); setAdvice(null); void op.run(() => getPlanningAssessment(point, range, token), setResult); };
  const recommend = () => { setAdvice(null); void op.run(() => getPlanningRecommendation(point, range, token), setAdvice); };
  useEffect(() => { check(); }, []);
  const periods = result?.data?.periods ?? [];
  return <>
    <View style={styles.group}>
      <Row title="Activity" description={form.title.trim() || 'Untitled activity'}/>
      <Row title="Location & time" description={`${form.location}\n${wib(range.start, true)}–${wib(range.end)} WIB`}/>
    </View>
    <View style={styles.forecast}>
      <Text style={styles.cardTitle}>Aeriva forecast</Text>
      {op.busy ? <Loading/> : null}
      {!result && !op.busy ? <Text style={styles.body}>Forecast advice and alternative times appear when the event date is supported.</Text> : null}
      {result?.status !== undefined && result.status !== 'available' ? <Text style={styles.body}>{contextMessage(result)}</Text> : null}
      {result?.data ? <>
        <Text style={styles.caption}>Generated {wib(result.data.generated_at, true)} WIB · {result.data.data_status} data{result.cached ? ' · Cached' : ''}</Text>
        {(expanded ? periods : periods.slice(0, 3)).map((item, i) => <View key={`${item.start}|${i}`} style={styles.group}>
          <Text style={styles.rowTitle}>{wib(item.start)}–{wib(item.end)} WIB · {item.caution_level ? cautionLabels[item.caution_level] : 'Insufficient data'}</Text>
          {item.indicators.map((indicator, j) => <View key={`${indicator.type}|${j}`} style={styles.reading}>
            <Text style={[styles.caption, styles.flex]}>{indicatorLabels[indicator.type] ?? indicator.type.replace(/_/g, ' ')}</Text>
            <Text style={styles.rowTitle}>{indicator.value === null ? 'Unavailable' : `${indicator.value} ${indicator.unit}`}</Text>
          </View>)}
        </View>)}
        {periods.length > 3 ? <ActionButton label={expanded ? 'Show fewer periods' : 'Show all periods'} kind="secondary" onPress={() => setExpanded(value => !value)}/> : null}
        <ActionButton label="Find a recommended time" kind="secondary" disabled={op.busy} onPress={recommend}/>
      </> : null}
      {advice ? advice.data?.recommended_period ? <Notice title="Suggested period" tint="yellow">
        {wib(advice.data.recommended_period.start, true)}–{wib(advice.data.recommended_period.end)} WIB · {cautionLabels[advice.data.recommended_period.caution_level]}.
        {'\n'}{advice.data.reasons.join(' · ')}{'\n'}Your schedule has not changed.
      </Notice> : <Text style={styles.body}>{contextMessage(advice)}</Text> : null}
      <View style={styles.badge}><Text style={styles.badgeText}>Data eksternal</Text></View>
      <Text style={styles.caption}>Environmental guidance is informational, not a guarantee of safe conditions.</Text>
      {!form.facilityId ? <Attribution/> : null}
    </View>
    <ActionButton label="Back to planning" onPress={onBack}/>
  </>;
}
export function VenuePlanning({ form, token, onChange, disabled = false }: {
  form: EventForm; token: string; onChange(value: EventForm): void; disabled?: boolean;
}) {
  const [screen, setScreen] = useState<'facility' | 'advisory' | null>(null);
  const [failure, setFailure] = useState<Failure | null>(null);
  const [showTypes, setShowTypes] = useState(false);
  const [geocodingBusy, setGeocodingBusy] = useState(false);
  const range = schedule(form);
  let point: Coordinates | null = null;
  try { point = parseCoordinates(form.latitude, form.longitude); } catch { point = null; }
  const close = () => { setScreen(null); setFailure(null); };
  const select = (facility: Facility) => {
    if (disabled || facility.status !== 'open') return;
    const label = `${facility.name} — ${facility.address}`.slice(0, 240);
    onChange(applyResolvedVenue(form, label, facility.location, facility.id)); close();
  };
  const ready = !!point && !!range && form.venueType !== 'indoor';
  return <View style={styles.group}>
    {!form.facilityId && !point ? <LocationLookup key={`${token}|${form.location}`} query={form.location} token={token} disabled={disabled || !token}
      onSelect={(label, coordinates) => onChange(applyResolvedVenue(form, label, coordinates))} fail={setFailure} onBusy={setGeocodingBusy}/> : null}
    {form.facilityId ? <Text style={styles.caption}>CourtSlot reference linked · Edit the location to remove it.</Text> : point ? <>
      <Text style={styles.caption}>Location linked for environmental guidance.</Text><Attribution/>
    </> : null}
    <ActionButton label={form.facilityId ? 'Change CourtSlot facility' : 'Choose from CourtSlot'} kind="secondary"
      disabled={disabled || !token || geocodingBusy} onPress={() => { Keyboard.dismiss(); setScreen('facility'); }}/>
    {form.facilityId ? <Text style={styles.caption}>Open the facility to check availability.</Text> : null}
    {point ? <>
      <FieldChoice label="Venue type" value={venueTypes.find(item => item.value === (form.venueType ?? 'unknown'))?.label ?? 'Not specified'}
        disabled={disabled} onPress={() => { Keyboard.dismiss(); setShowTypes(true); }}/>
      <Text style={styles.caption}>Choose whether the activity takes place indoors, outdoors or both.</Text>
      {showTypes && !disabled ? <PlanningSheet title="Venue type" onClose={() => setShowTypes(false)}>
        {venueTypes.map(item => <SheetOption key={item.value} title={item.label} selected={item.value === (form.venueType ?? 'unknown')}
          onPress={() => { onChange({ ...form, venueType: item.value }); setShowTypes(false); }}/>) }
      </PlanningSheet> : null}
    </> : null}
    <ActionButton label="Environmental conditions" kind="secondary" disabled={disabled || !token || !ready}
      onPress={() => { Keyboard.dismiss(); setScreen('advisory'); }}/>
    <Text style={styles.caption}>{form.venueType === 'indoor' ? 'Outdoor advisory is not applicable to indoor venues.' : ready ? 'View Aeriva weather and air quality guidance.' : 'Confirm a location and future schedule to view guidance.'}</Text>
    <Modal visible={screen !== null || failure !== null} animationType="slide" presentationStyle="fullScreen" onRequestClose={close}>
      <OrganizerShell>
        {screen ? <View style={[styles.screenContent, failure && styles.hidden]}>
          <BrandHeader title={screen === 'facility' ? 'Choose a facility' : 'Environmental conditions'}
            subtitle={screen === 'facility' ? 'Venue and slot references from CourtSlot.' : 'Weather advisory for the event location and time.'} onBack={close}/>
          {screen === 'facility' ? <FacilityPicker token={token} range={range} initialId={form.facilityId} onSelect={select} fail={setFailure}/>
            : point && range ? <AerivaAdvisory form={form} point={point} range={range} token={token} onBack={close} fail={setFailure}/> : null}
        </View> : null}
        {failure ? <View style={styles.screenContent}>
          <BrandHeader title="Information unavailable" subtitle="Your activity can still be managed." onBack={close}/>
          <Notice title="External information unavailable" tint="yellow" large>{failure.message}{'\n'}Use the back button to return to the event form.</Notice>
          <ActionButton label="Try again" onPress={() => { const retry = failure.retry; setFailure(null); retry(); }}/>
        </View> : null}
      </OrganizerShell>
    </Modal>
  </View>;
}
const styles = StyleSheet.create({
  group: { gap: 10 }, screenContent: { gap: 15 }, hidden: { display: 'none' },
  row: { borderWidth: 1, borderColor: theme.border, borderRadius: 16, paddingHorizontal: 16, paddingVertical: 12, minHeight: 62, backgroundColor: theme.surface, gap: 5 },
  field: { borderWidth: 1, borderColor: theme.border, borderRadius: 16, paddingHorizontal: 16, paddingVertical: 12, minHeight: 66, backgroundColor: theme.surface, gap: 7 },
  rowTitle: { fontFamily: theme.fontBold, color: theme.ink, fontSize: 13, lineHeight: 16, includeFontPadding: false },
  caption: { fontFamily: theme.fontRegular, color: theme.muted, fontSize: 12, lineHeight: 15, includeFontPadding: false },
  fieldLabel: { fontFamily: theme.fontRegular, color: theme.muted, fontSize: 13, lineHeight: 16, includeFontPadding: false },
  fieldValue: { fontFamily: theme.fontRegular, color: theme.ink, fontSize: 14, lineHeight: 18, includeFontPadding: false },
  notice: { borderWidth: 1, borderColor: theme.border, borderRadius: 16, padding: 16, gap: 5, backgroundColor: theme.surface },
  noticeTitle: { fontFamily: theme.fontBold, color: theme.ink, fontSize: 14, lineHeight: 17, includeFontPadding: false },
  cardTitle: { fontFamily: theme.fontBold, color: theme.ink, fontSize: 17, lineHeight: 21, includeFontPadding: false },
  body: { fontFamily: theme.fontRegular, color: theme.muted, fontSize: 13, lineHeight: 16, includeFontPadding: false },
  forecast: { borderWidth: 1, borderColor: theme.border, borderRadius: 16, padding: 16, gap: 15, backgroundColor: theme.surface },
  badge: { alignSelf: 'flex-start', backgroundColor: theme.paleBlue, borderWidth: 1, borderColor: theme.border, borderRadius: 20, paddingHorizontal: 12, paddingVertical: 6 },
  badgeText: { fontFamily: theme.fontBold, color: theme.blue, fontSize: 11, lineHeight: 13, width: 58, includeFontPadding: false },
  selected: { backgroundColor: theme.paleBlue }, yellow: { backgroundColor: theme.yellow }, pressed: { opacity: 0.75 },
  fieldRow: { flexDirection: 'row', alignItems: 'center', gap: 8 }, fieldDisabled: { opacity: 0.6 },
  backdrop: { flex: 1, backgroundColor: 'rgba(0,0,0,0.42)', justifyContent: 'flex-end' },
  sheet: { backgroundColor: theme.cream, borderTopLeftRadius: theme.screenRadius, borderTopRightRadius: theme.screenRadius,
    paddingHorizontal: theme.horizontalPadding, paddingTop: 12, maxHeight: '80%', gap: 12 },
  handle: { height: 4, width: 38, borderRadius: 4, backgroundColor: '#B7C5CD', alignSelf: 'center' },
  sheetHeading: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: 8 },
  sheetTitle: { fontFamily: theme.fontBold, fontSize: 20, color: theme.ink },
  closeButton: { width: 44, height: 44, justifyContent: 'center', alignItems: 'center' },
  sheetList: { flexGrow: 0 }, sheetContent: { gap: 8, paddingBottom: 10 },
  option: { minHeight: 48, borderBottomWidth: StyleSheet.hairlineWidth, borderColor: '#B7C5CD',
    paddingHorizontal: 8, paddingVertical: 12, flexDirection: 'row', alignItems: 'center', gap: 12 },
  optionText: { gap: 4 }, optionTitle: { fontFamily: theme.fontRegular, fontSize: 14, color: theme.ink },
  credit: { fontFamily: theme.fontRegular, color: theme.muted, fontSize: 10, lineHeight: 15 },
  attribution: { flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'center', columnGap: 6, rowGap: 2 }, reading: { flexDirection: 'row', gap: 8 }, flex: { flex: 1 },
});

import React, { useCallback, useState } from 'react';
import { useFocusEffect, useRouter } from 'expo-router';
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from 'react-native';
import { useAuth } from '../auth/AuthProvider';
import { theme } from '../theme';
import { EventPosterImage } from '../ui/EventPosterImage';
import { ActivityRow, EmptyState, ErrorState, PageHeading, ParticipantShell, SectionTitle } from './Components';
import { fetchEvents, fetchMyRegistrations, formatEventDate, registrationTab, type Event, type MyRegistration } from './api';
import { useSavedEvents } from './SavedEvents';
const tabs = ['Upcoming', 'Waitlist', 'Past'] as const;

function RegistrationPoster({ event, index }: { event?: Event; index: number }) {
  return <View style={[styles.thumbnail, { backgroundColor: index % 2 ? theme.paleBlue : theme.palePink }]}>
    {event?.poster_file ? <EventPosterImage eventId={event.id} file={event.poster_file}
      crop={{ focus_x: event.poster_focus_x ?? 0.5, focus_y: event.poster_focus_y ?? 0.5, zoom: event.poster_zoom ?? 1 }} />
      : <View style={styles.circle} />}
  </View>;
}
export function MyEventsScreen() {
  const router = useRouter();
  const { state } = useAuth();
  const token = state.kind === 'signedIn' ? state.stored.token : '';
  const saved = useSavedEvents();
  const [active, setActive] = useState<(typeof tabs)[number]>('Upcoming');
  const [registrations, setRegistrations] = useState<MyRegistration[]>([]);
  const [catalog, setCatalog] = useState<Event[]>([]);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const load = useCallback(async () => {
    if (!token) return;
    setBusy(true); setError(null);
    try {
      const [mine, events] = await Promise.all([fetchMyRegistrations(token), fetchEvents()]);
      setRegistrations(mine.items); setCatalog(events.items);
    } catch { setError('Could not load your activities. Check your connection.'); }
    finally { setBusy(false); }
  }, [token]);
  useFocusEffect(useCallback(() => { void load(); }, [load]));
  const filtered = registrations.filter(item => registrationTab(item) === active);
  const savedEvents = catalog.filter(event => saved.has(event.id));
  const waitlistCount = registrations.filter(r => registrationTab(r) === 'Waitlist').length;
  return <ParticipantShell tab="My Events">
    <PageHeading title="My Events" subtitle="All your plans, in one place." />
    <View style={styles.segment} accessibilityRole="tablist">
      {tabs.map(tab => <Pressable key={tab} onPress={() => setActive(tab)} accessibilityRole="tab"
        accessibilityState={{ selected: active === tab }} style={[styles.segmentOption, active === tab && styles.selected]}>
        <Text style={[styles.segmentText, active === tab && styles.selectedText]}>{tab}</Text>
      </Pressable>)}
    </View>
    <SectionTitle title={active === 'Upcoming' ? 'Your activities' : active === 'Waitlist' ? 'Your waitlist' : 'Past activities'} />
    {busy ? <ActivityIndicator color={theme.blue}/> : error ? <ErrorState message={error} retry={() => void load()}/> :
      filtered.length ? filtered.map((registration, index) => <Pressable key={registration.id}
        style={styles.registrationRow} onPress={() => router.push({ pathname: '/participation/[id]', params: { id: String(registration.id) } })}
        accessibilityRole="button" accessibilityLabel={`View participation for ${registration.event_title}`}>
        <RegistrationPoster event={catalog.find(event => event.id === registration.event_id)} index={index} />
        <View style={styles.info}><Text style={styles.eventTitle} numberOfLines={2}>{registration.event_title}</Text>
          <Text style={styles.date}>{formatEventDate(registration.event_starts_at)} · {registration.status}</Text>
          <Text style={styles.link}>View activity  ›</Text></View>
      </Pressable>) : <EmptyState message={`No ${active.toLowerCase()} activities yet.`}/>}
    {active === 'Upcoming' && waitlistCount > 0 ? <Pressable style={styles.banner} onPress={() => setActive('Waitlist')} accessibilityRole="button">
      <Text style={styles.bannerHeading}>Waiting for a spot?</Text>
      <Text style={styles.bannerBody}>We'll let you know when a place opens.</Text>
      <Text style={styles.bannerLink}>View waitlist  →</Text>
    </Pressable> : null}
    {active === 'Upcoming' ? <>
      <SectionTitle title="Saved for later" />
      {savedEvents.length ? savedEvents.map((event, index) => <ActivityRow key={event.id} event={event} index={index}
        onPress={() => router.push({ pathname: '/event/[id]', params: { id: String(event.id) } })}/>) :
        <EmptyState message="Save an activity from Explore to find it here."/>}
    </> : null}
  </ParticipantShell>;
}
const styles = StyleSheet.create({
  segment: { borderWidth: 1, borderColor: theme.border, height: 50, borderRadius: 25, backgroundColor: theme.surface,
    padding: 5, flexDirection: 'row', gap: 4 },
  segmentOption: { flex: 1, borderRadius: 20, alignItems: 'center', justifyContent: 'center' },
  selected: { backgroundColor: '#F77279' },
  segmentText: { fontFamily: theme.fontBold, fontSize: 12, color: theme.muted },
  selectedText: { color: '#FFFFFF' },
  registrationRow: { minHeight: 102, padding: 11, flexDirection: 'row', alignItems: 'center', gap: 15,
    backgroundColor: theme.surface, borderRadius: 17, borderWidth: 1, borderColor: theme.border },
  thumbnail: { width: 86, height: 78, borderRadius: 12, alignItems: 'center', justifyContent: 'center' },
  circle: { width: 55, height: 52, borderRadius: 28, backgroundColor: theme.yellow },
  info: { flex: 1, justifyContent: 'space-between', alignSelf: 'stretch', paddingVertical: 4 },
  eventTitle: { fontFamily: theme.fontBold, color: theme.ink, fontSize: 14 },
  date: { fontFamily: theme.fontRegular, color: theme.muted, fontSize: 11 },
  link: { fontFamily: theme.fontBold, color: theme.blue, fontSize: 11 },
  banner: { backgroundColor: theme.yellow, borderRadius: 18, borderWidth: 1, borderColor: theme.border, padding: 17, gap: 10, minHeight: 115 },
  bannerHeading: { fontFamily: theme.fontBold, color: theme.blue, fontSize: 18 },
  bannerBody: { fontFamily: theme.fontRegular, color: theme.blue, fontSize: 12 },
  bannerLink: { fontFamily: theme.fontBold, color: theme.blue, fontSize: 12 },
});

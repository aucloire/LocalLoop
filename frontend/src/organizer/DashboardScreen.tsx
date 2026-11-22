import React, { useCallback, useState } from 'react';
import { useFocusEffect, useRouter } from 'expo-router';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { useAuth } from '../auth/AuthProvider';
import { theme } from '../theme';
import { getOrganizerDashboard, getOrganizerEvents, getParticipationSummary, organizerError, type OrganizerDashboard, type OrganizerEvent } from './api';
import { EmptyMessage, ErrorNotice, EventCard, LargeHeading, Loading, OrganizerShell, organizerStyles } from './Components';

export function DashboardScreen() {
  const router = useRouter();
  const { state } = useAuth();
  const token = state.kind === 'signedIn' ? state.stored.token : '';
  const [dashboard, setDashboard] = useState<OrganizerDashboard | null>(null);
  const [events, setEvents] = useState<OrganizerEvent[]>([]);
  const [pending, setPending] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const load = useCallback(async () => {
    if (!token) return;
    setLoading(true); setError(null); setPending(null);
    try {
      const [stats, list] = await Promise.all([getOrganizerDashboard(token), getOrganizerEvents(token)]);
      setDashboard(stats); setEvents(list.items);
      const published = list.items.filter(x => x.status === 'published');
      if (!published.length) setPending(0);
      else {
        // No guessed reminder counts. Show only if every owned event summary loads.
        const answers = await Promise.allSettled(published.map(x => getParticipationSummary(x.id, token)));
        if (answers.every(x => x.status === 'fulfilled')) {
          setPending(answers.reduce((sum, x) => sum + (x.status === 'fulfilled' ? x.value.reconfirmation_unanswered : 0), 0));
        }
      }
    } catch (failure) { setError(organizerError(failure)); }
    finally { setLoading(false); }
  }, [token]);
  useFocusEffect(useCallback(() => { void load(); }, [load]));
  const activeCount = events.filter(event => event.status === 'published' && (!event.ends_at || new Date(event.ends_at).getTime() > Date.now())).length;
  const featured = [...events].sort((a, b) => (a.status === 'published' ? -1 : 1) - (b.status === 'published' ? -1 : 1)).slice(0, 3);
  return <OrganizerShell tab="Dashboard">
    <View style={styles.heading}><Text style={organizerStyles.title}>Organizer</Text>
      <Text style={organizerStyles.subtitle}>Your local community starts here.</Text></View>
    <Pressable accessibilityRole="button" accessibilityLabel="Create an activity" onPress={() => router.push('/organizer-event/new')}
      style={({ pressed }) => [styles.create, pressed && styles.pressed]}>
      <Text style={styles.createTitle}>Create an activity  →</Text>
      <Text style={styles.createCaption}>Bring people together in your area.</Text>
    </Pressable>
    <LargeHeading>Your overview</LargeHeading>
    {loading ? <Loading/> : error ? <ErrorNotice message={error} retry={() => void load()}/> : dashboard ? <View style={styles.stats}>
      <View style={[styles.stat, { backgroundColor: theme.paleBlue }]}>
        <Text style={styles.number}>{activeCount.toString().padStart(2, '0')}</Text>
        <Text style={styles.statLabel}>Active events</Text>
      </View>
      <View style={[styles.stat, { backgroundColor: theme.yellow }]}>
        <Text style={styles.number}>{dashboard.confirmed_registrations + dashboard.waitlisted_registrations}</Text>
        <Text style={styles.statLabel}>Registrations</Text>
      </View>
    </View> : null}
    <LargeHeading>Needs attention</LargeHeading>
    {loading || error ? null : pending === null ? <Text style={organizerStyles.helper}>Reconfirmation information is not available yet.</Text> : pending > 0 ?
      <Pressable accessibilityRole="button" onPress={() => router.push('/organizer-events')}
        style={({ pressed }) => [styles.alert, pressed && styles.pressed]}>
        <Text style={styles.alertTitle}>Reconfirmation pending</Text>
        <Text style={styles.alertCaption}>{pending} confirmed attendees have not recorded an attendance response. Review your events.</Text>
      </Pressable> : <View style={styles.alert}>
        <Text style={styles.alertTitle}>All caught up</Text>
        <Text style={styles.alertCaption}>{events.some(event => event.status === 'published')
          ? 'No pending attendee responses.' : 'No published events need attendance responses yet.'}</Text>
      </View>}
    <LargeHeading>Your events</LargeHeading>
    {!loading && !error && !featured.length ? <EmptyMessage>You have no activities yet. Create your first event.</EmptyMessage> : null}
    {featured.map(event => <EventCard key={event.id} compact event={event}
      onPress={() => router.push({ pathname: '/organizer-event/[id]', params: { id: String(event.id) } })} />)}
  </OrganizerShell>;
}
const styles = StyleSheet.create({
  heading: { gap: 10, marginTop: 16, marginBottom: 4 },
  create: { minHeight: 93, backgroundColor: theme.blue, borderRadius: 23, borderColor: theme.border, borderWidth: 1, padding: 20, gap: 10 },
  createTitle: { fontFamily: theme.fontBold, color: '#FFFFFF', fontSize: 20 },
  createCaption: { fontFamily: theme.fontRegular, color: '#FFFFFF', fontSize: 12 },
  stats: { flexDirection: 'row', gap: 14, marginTop: -10 },
  stat: { flex: 1, minHeight: 108, borderColor: theme.border, borderWidth: 1, borderRadius: 17, padding: 17, justifyContent: 'center', gap: 4 },
  number: { fontFamily: theme.fontBold, color: theme.blue, fontSize: 32, lineHeight: 39 },
  statLabel: { fontFamily: theme.fontBold, color: theme.blue, fontSize: 12 },
  alert: { minHeight: 69, backgroundColor: theme.palePink, borderRadius: 17, borderColor: theme.border, borderWidth: 1, padding: 16, gap: 7, marginTop: -10 },
  alertTitle: { fontFamily: theme.fontBold, color: theme.blue, fontSize: 14 },
  alertCaption: { fontFamily: theme.fontRegular, color: theme.blue, fontSize: 12 },
  pressed: { opacity: 0.75 },
});

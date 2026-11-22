import React, { useCallback, useState } from 'react';
import { useFocusEffect, useRouter } from 'expo-router';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { useAuth } from '../auth/AuthProvider';
import { theme } from '../theme';
import { getOrganizerEvents, organizerError, type OrganizerEvent } from './api';
import { ErrorNotice, Header, Loading, OrganizerShell } from './Components';
export function OrganizerInsightsScreen() {
  const router = useRouter();
  const { state } = useAuth();
  const token = state.kind === 'signedIn' ? state.stored.token : '';
  const [events, setEvents] = useState<OrganizerEvent[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const load = useCallback(async () => {
    if (!token) return;
    setLoading(true); setError(null);
    try { setEvents((await getOrganizerEvents(token)).items.filter(item => item.status !== 'draft')); }
    catch (failure) { setError(organizerError(failure)); }
    finally { setLoading(false); }
  }, [token]);
  useFocusEffect(useCallback(() => { void load(); }, [load]));
  return <OrganizerShell tab="Insights">
    <Header title="Audience Insights" subtitle="Select an event to review registrations and attendance." />
    {loading ? <Loading /> : error ? <ErrorNotice message={error} retry={() => void load()} /> :
      events.length ? <View style={styles.list}>{events.map(event => <Pressable key={event.id} accessibilityRole="button"
        onPress={() => router.push({ pathname: '/organizer-event/audience/[id]', params: { id: String(event.id) } })}
        style={styles.row}>
        <Text style={styles.title}>{event.title}</Text><Text style={styles.meta}>View event insights  ›</Text>
      </Pressable>)}</View> : <Text style={styles.meta}>Publish an event to see audience insights.</Text>}
  </OrganizerShell>;
}
const styles = StyleSheet.create({
  list: { gap: 10 },
  row: { padding: 16, borderRadius: 16, minHeight: 62, borderWidth: 1, borderColor: theme.border,
    backgroundColor: theme.surface, gap: 7 },
  title: { color: theme.ink, fontFamily: theme.fontBold, fontSize: 13 },
  meta: { color: theme.muted, fontFamily: theme.fontRegular, fontSize: 12 },
});

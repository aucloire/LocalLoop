import React, { useCallback, useEffect, useState } from 'react';
import { ActivityIndicator, FlatList, Pressable, StyleSheet, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { useAuth } from '../auth/AuthProvider';
import { ApiError, request, userFacingError } from '../api/client';
import { theme } from '../theme';

type Event = { id: number; title: string; status?: string; location?: string | null; starts_at?: string | null };
type Dashboard = { event_count: number; published_events: number; draft_events: number; confirmed_registrations: number };
export function HomeScreen({ kind }: { kind: 'participant' | 'organizer' }) {
  const { state, signOut } = useAuth();
  const [items, setItems] = useState<Event[]>([]);
  const [dashboard, setDashboard] = useState<Dashboard | null>(null);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const token = state.kind === 'signedIn' ? state.stored.token : '';
  const name = state.kind === 'signedIn' ? (state.profile.full_name || state.profile.email) : '';
  const load = useCallback(async () => {
    setBusy(true); setError(null);
    try {
      if (kind === 'organizer') {
        const [events, stats] = await Promise.all([
          request<{items: Event[]}>('/api/organizer/events', { token }),
          request<Dashboard>('/api/organizer/dashboard', { token }),
        ]);
        setItems(events.items); setDashboard(stats);
      } else {
        const events = await request<{items: Event[]}>('/api/events');
        setItems(events.items);
      }
    } catch (failure) {
      if (failure instanceof ApiError && failure.status === 401) {
        await signOut();
      } else {
        setError(userFacingError(failure));
      }
    }
    finally { setBusy(false); }
  }, [kind, token, signOut]);
  useEffect(() => { void load(); }, [load]);

  return <SafeAreaView style={styles.safe} edges={['top', 'left', 'right', 'bottom']}>
    <FlatList style={{ flex: 1 }} contentContainerStyle={styles.content}
      data={items} keyExtractor={item => `${item.id}`}
      ListHeaderComponent={<View style={styles.header}>
        <Text style={styles.brand}>localloop.</Text>
        <Text style={styles.heading}>{kind === 'organizer' ? 'Organizer dashboard' : 'Explore events'}</Text>
        <Text style={styles.subtitle}>Hello, {name}</Text>
        <Text style={styles.note}>Live API preview · Full screen layout to follow from Figma.</Text>
        {dashboard ? <View style={styles.stats}><Text style={styles.statText}>Events: {dashboard.event_count}</Text><Text style={styles.statText}>Published: {dashboard.published_events}</Text><Text style={styles.statText}>Registrations: {dashboard.confirmed_registrations}</Text></View> : null}
        <View style={styles.actions}>
          <Pressable accessibilityRole="button" onPress={() => void load()}><Text style={styles.action}>Refresh</Text></Pressable>
          <Pressable accessibilityRole="button" onPress={() => void signOut()}><Text style={styles.action}>Sign out</Text></Pressable>
        </View>
        {busy ? <ActivityIndicator color={theme.blue} /> : null}
        {error ? <Text accessibilityRole="alert" style={styles.error}>{error}</Text> : null}
      </View>}
      renderItem={({ item }) => <View style={styles.card}>
        <Text style={styles.cardTitle}>{item.title}</Text>
        <Text style={styles.cardText}>{item.location || item.status || 'Event details coming soon'}</Text>
        {item.starts_at ? <Text style={styles.cardText}>{new Date(item.starts_at).toLocaleString()}</Text> : null}
      </View>}
      ListEmptyComponent={!busy && !error ? <Text style={styles.subtitle}>No events to show yet.</Text> : undefined} />
  </SafeAreaView>;
}
const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: theme.cream },
  content: { padding: 24, gap: 12 },
  header: { gap: 12, marginBottom: 8 },
  brand: { color: theme.blue, fontSize: 15, fontWeight: '700' },
  heading: { color: theme.ink, fontSize: 27, fontWeight: '700' },
  subtitle: { color: theme.muted, fontSize: 14 },
  note: { color: theme.muted, fontSize: 12, fontStyle: 'italic' },
  stats: { backgroundColor: theme.paleBlue, padding: 14, borderRadius: 16, gap: 5 },
  statText: { color: theme.ink, fontWeight: '600' },
  actions: { flexDirection: 'row', justifyContent: 'space-between', paddingVertical: 10 },
  action: { color: theme.blue, fontWeight: '700' },
  card: { padding: 16, backgroundColor: theme.surface, borderRadius: theme.radius, borderWidth: 1, borderColor: theme.border, gap: 6 },
  cardTitle: { fontSize: 16, fontWeight: '700', color: theme.ink },
  cardText: { fontSize: 13, color: theme.muted },
  error: { fontSize: 13, color: theme.danger },
});

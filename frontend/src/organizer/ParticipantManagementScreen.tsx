import React, { useCallback, useState } from 'react';
import { useFocusEffect } from 'expo-router';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { useAuth } from '../auth/AuthProvider';
import { theme } from '../theme';
import { getEventParticipants, getOrganizerEvent, getParticipationSummary, organizerError,
  type OrganizerEvent, type ParticipantRosterItem, type ParticipationSummary } from './api';
import { ErrorNotice, Header, Loading, OrganizerShell } from './Components';

type Filter = 'confirmed' | 'waitlisted' | 'cancelled' | 'all';
const tabs: { key: Filter; label: string }[] = [
  { key: 'confirmed', label: 'Confirmed' }, { key: 'waitlisted', label: 'Waitlist' },
  { key: 'cancelled', label: 'Cancelled' }, { key: 'all', label: 'All' },
];
export function ParticipantManagementScreen({ id }: { id: number }) {
  const { state } = useAuth();
  const token = state.kind === 'signedIn' ? state.stored.token : '';
  const [event, setEvent] = useState<OrganizerEvent | null>(null);
  const [items, setItems] = useState<ParticipantRosterItem[]>([]);
  const [summary, setSummary] = useState<ParticipationSummary | null>(null);
  const [filter, setFilter] = useState<Filter>('all');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const load = useCallback(async () => {
    if (!token || !Number.isSafeInteger(id) || id <= 0) { setError('Invalid event ID or session.'); setLoading(false); return; }
    setLoading(true); setError(null);
    try {
      const [owned, roster, stats] = await Promise.all([
        getOrganizerEvent(id, token), getEventParticipants(id, token), getParticipationSummary(id, token),
      ]);
      setEvent(owned); setItems(roster.items); setSummary(stats);
    } catch (failure) { setError(organizerError(failure)); }
    finally { setLoading(false); }
  }, [id, token]);
  useFocusEffect(useCallback(() => { void load(); }, [load]));
  const visible = items.filter(item => filter === 'all' || item.status === filter);
  return <OrganizerShell>
    <Header title="Participants" subtitle="Participant list and registration statuses." back />
    {loading ? <Loading /> : !event ? <ErrorNotice message={error || 'Event unavailable.'} retry={() => void load()} /> : <>
      <View style={styles.capacity}>
        <Text style={styles.count}>{summary?.confirmed ?? 0} / {event.capacity}</Text>
        <Text style={styles.hint}>Confirmed spots</Text>
        <View style={styles.filters}>{tabs.map(tab => <Pressable key={tab.key} accessibilityRole="button"
          accessibilityState={{ selected: filter === tab.key }} onPress={() => setFilter(tab.key)}>
          <Text style={[styles.tab, filter === tab.key && styles.selected]}>{tab.label}</Text>
        </Pressable>)}</View>
      </View>
      <ErrorNotice message={error} retry={() => void load()} />
      <View style={styles.cards}>{visible.length ? visible.map(person => <View key={person.registration_id} style={styles.row}>
        <Text style={styles.name}>{person.full_name?.trim() || `Participant #${person.registration_id}`}</Text>
        <Text style={styles.hint}>{person.status === 'confirmed' ? 'Confirmed' : person.status === 'waitlisted' ? 'Waitlisted' : 'Cancelled'} · Registration #{person.registration_id}</Text>
        {person.status === 'confirmed' ? <Text style={styles.hint}>Attendance: {person.checked_in_at ? 'Checked in' : person.reconfirmation_intent?.replace('_', ' ') || 'Not yet reconfirmed'}</Text> : null}
      </View>) : <Text style={styles.hint}>No participants in this category.</Text>}</View>
      <Text style={styles.hint}>Check-in is available from the separate Check-in screen in Manage event.</Text>
    </>}
  </OrganizerShell>;
}
const styles = StyleSheet.create({
  capacity: { borderWidth: 1, borderColor: theme.border, backgroundColor: theme.surface, borderRadius: 16,
    padding: 16, gap: 5 },
  count: { fontSize: 29, color: theme.blue, fontFamily: theme.fontBold },
  hint: { fontSize: 12, lineHeight: 17, color: theme.muted, fontFamily: theme.fontRegular },
  filters: { flexDirection: 'row', flexWrap: 'wrap', gap: 11, marginTop: 2 },
  tab: { color: theme.muted, fontSize: 11, fontFamily: theme.fontBold },
  selected: { color: theme.blue, textDecorationLine: 'underline' },
  cards: { gap: 10 },
  row: { minHeight: 62, borderWidth: 1, borderColor: theme.border, borderRadius: 16,
    backgroundColor: theme.surface, paddingHorizontal: 16, paddingVertical: 12, gap: 5 },
  name: { fontFamily: theme.fontBold, fontSize: 13, color: theme.ink },
});

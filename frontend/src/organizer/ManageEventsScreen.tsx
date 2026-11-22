import React, { useCallback, useMemo, useState } from 'react';
import { useFocusEffect, useRouter } from 'expo-router';
import { Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { useAuth } from '../auth/AuthProvider';
import { theme } from '../theme';
import { eventDisplayStatus, getOrganizerEvents, organizerError, type OrganizerEvent } from './api';
import { ActionButton, EmptyMessage, ErrorNotice, EventCard, Header, Loading, OrganizerShell } from './Components';

type EventFilter = 'All' | 'Draft' | 'Published' | 'Completed';
export function ManageEventsScreen() {
  const router = useRouter();
  const { state } = useAuth();
  const token = state.kind === 'signedIn' ? state.stored.token : '';
  const [events, setEvents] = useState<OrganizerEvent[]>([]);
  const [filter, setFilter] = useState<EventFilter>('All');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const load = useCallback(async () => {
    if (!token) return;
    setLoading(true); setError(null);
    try { setEvents((await getOrganizerEvents(token)).items); }
    catch (failure) { setError(organizerError(failure)); }
    finally { setLoading(false); }
  }, [token]);
  useFocusEffect(useCallback(() => { void load(); }, [load]));
  const shown = useMemo(() => events.filter(event => filter === 'All' || eventDisplayStatus(event) === filter), [events, filter]);
  return <OrganizerShell tab="Events">
    <Header title="Manage Events" subtitle="Manage drafts and published events." />
    <View style={styles.filter} accessibilityRole="tablist">
      {(['All','Draft','Published','Completed'] as const).map(name => <Pressable key={name}
        accessibilityRole="tab" accessibilityState={{ selected: filter === name }} onPress={() => setFilter(name)}
        style={[styles.chip, filter === name && styles.chipSelected]}>
        <Text style={[styles.chipText, filter === name && styles.chipActive]}>{name}</Text>
      </Pressable>)}
    </View>
    {loading ? <Loading/> : error ? <ErrorNotice message={error} retry={() => void load()}/> :
      shown.length ? shown.map(event => <EventCard key={event.id} event={event}
        onPress={() => router.push({ pathname: '/organizer-event/[id]', params: { id: String(event.id) } })} />) :
        <EmptyMessage>{filter === 'All' ? 'No events yet. Create one to get started.' : `No ${filter.toLowerCase()} events right now.`}</EmptyMessage>}
    <ActionButton label="Create new event" onPress={() => router.push('/organizer-event/new')} />
  </OrganizerShell>;
}
const styles = StyleSheet.create({
  filter: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', borderWidth: 1, borderColor: theme.border, borderRadius: 17,
    minHeight: 49, paddingHorizontal: 9, paddingVertical: 7, gap: 2 },
  chip: { minHeight: 32, paddingHorizontal: 7, borderRadius: 16, justifyContent: 'center' },
  chipSelected: { backgroundColor: theme.paleBlue },
  chipText: { color: theme.blue, fontFamily: theme.fontBold, fontSize: 12 },
  chipActive: { color: theme.blue },
});

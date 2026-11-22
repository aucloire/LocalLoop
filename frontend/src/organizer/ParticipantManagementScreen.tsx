import React, { useCallback, useState } from 'react';
import { useFocusEffect } from 'expo-router';
import { Alert, Pressable, StyleSheet, Text, View } from 'react-native';
import { useAuth } from '../auth/AuthProvider';
import { theme } from '../theme';
import {
  checkInParticipant, getEventParticipants, getOrganizerEvent, getParticipationSummary,
  organizerError, wibDate, wibTime,
  type OrganizerEvent, type ParticipantRosterItem, type ParticipationSummary,
} from './api';
import { canCheckIn, type RosterStatus } from './rosterRules';
import { ActionButton, ErrorNotice, Header, InfoCard, Loading, OrganizerShell } from './Components';

type Filter = 'all' | RosterStatus;
const choices: { key: Filter; label: string }[] = [
  { key: 'all', label: 'All' }, { key: 'confirmed', label: 'Confirmed' },
  { key: 'waitlisted', label: 'Waitlist' }, { key: 'cancelled', label: 'Cancelled' },
];

export function ParticipantManagementScreen({ id }: { id: number }) {
  const { state } = useAuth();
  const token = state.kind === 'signedIn' ? state.stored.token : '';
  const [event, setEvent] = useState<OrganizerEvent | null>(null);
  const [items, setItems] = useState<ParticipantRosterItem[]>([]);
  const [summary, setSummary] = useState<ParticipationSummary | null>(null);
  const [filter, setFilter] = useState<Filter>('all');
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!token || !Number.isSafeInteger(id) || id <= 0) {
      setError('Invalid event ID or session.'); setLoading(false); return;
    }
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

  const checkIn = (person: ParticipantRosterItem) => {
    if (!event || !canCheckIn(person, event.status) || busyId) return;
    const displayName = person.full_name?.trim() || `Participant #${person.registration_id}`;
    Alert.alert('Confirm check-in', `Mark ${displayName} as present?`, [
      { text: 'Cancel', style: 'cancel' },
      { text: 'Check in', onPress: () => {
        void (async () => {
          setBusyId(person.participant_id); setError(null);
          try {
            await checkInParticipant(id, person.participant_id, token);
            const [roster, stats] = await Promise.all([
              getEventParticipants(id, token), getParticipationSummary(id, token),
            ]);
            setItems(roster.items); setSummary(stats);
          } catch (failure) { setError(organizerError(failure)); }
          finally { setBusyId(null); }
        })();
      } },
    ]);
  };

  const visible = items.filter(item => filter === 'all' || item.status === filter);
  return <OrganizerShell>
    <Header title="Participants" subtitle={event?.title || 'Manage attendees & waitlist'} back />
    {loading ? <Loading /> : !event ? <ErrorNotice message={error || 'Event unavailable.'} retry={() => void load()} /> : <>
      <InfoCard title="Attendance overview" tint="blue">
        {summary ? `${summary.confirmed} confirmed · ${summary.waitlisted} waitlisted · ${summary.checked_in} checked in` : 'Summary unavailable'}
      </InfoCard>
      {summary && summary.reconfirmation_unanswered > 0 ?
        <InfoCard title="Reconfirmation pending" tint="pink">
          {`${summary.reconfirmation_unanswered} confirmed participants have not responded yet.`}
        </InfoCard> : null}
      <View style={styles.filters}>
        {choices.map(choice => {
          const active = filter === choice.key;
          const count = choice.key === 'all' ? items.length : items.filter(item => item.status === choice.key).length;
          return <Pressable key={choice.key} accessibilityRole="button" accessibilityState={{ selected: active }}
            onPress={() => setFilter(choice.key)} style={[styles.filter, active && styles.filterActive]}>
            <Text style={[styles.filterText, active && styles.filterTextActive]}>{`${choice.label} (${count})`}</Text>
          </Pressable>;
        })}
      </View>
      <ErrorNotice message={error} retry={() => void load()} />
      {visible.length === 0 ? <Text style={styles.empty}>No registrations in this category.</Text> :
        visible.map(person => <View key={person.registration_id} style={styles.card}>
          <View style={styles.cardHead}>
            <Text style={styles.name}>{person.full_name?.trim() || `Participant #${person.registration_id}`}</Text>
            <Text style={styles.status}>{person.status.toUpperCase()}</Text>
          </View>
          <Text style={styles.meta}>Registered {wibDate(person.registered_at)} · {wibTime(person.registered_at)}</Text>
          {person.status === 'confirmed' ? <>
            <Text style={styles.meta}>Reconfirmation: {person.reconfirmation_intent?.replace('_', ' ') || 'No response'}</Text>
            {person.checked_in_at ? <Text style={styles.checked}>
              Checked in · {wibDate(person.checked_in_at)} {wibTime(person.checked_in_at)}
            </Text> : event.status === 'published' ?
              <ActionButton label="Check in" disabled={!!busyId} busy={busyId === person.participant_id}
                onPress={() => checkIn(person)} /> : null}
          </> : null}
        </View>)}
    </>}
  </OrganizerShell>;
}

const styles = StyleSheet.create({
  filters: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  filter: { paddingHorizontal: 12, paddingVertical: 9, borderRadius: 15, borderWidth: 1,
    borderColor: theme.border, backgroundColor: theme.surface },
  filterActive: { backgroundColor: theme.blue },
  filterText: { color: theme.blue, fontFamily: theme.fontBold, fontSize: 11 },
  filterTextActive: { color: '#FFFFFF' },
  empty: { color: theme.muted, fontFamily: theme.fontRegular, fontSize: 13, paddingVertical: 20 },
  card: { borderWidth: 1, borderColor: theme.border, backgroundColor: theme.surface,
    borderRadius: 17, padding: 16, gap: 10 },
  cardHead: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'flex-start', gap: 10 },
  name: { flex: 1, color: theme.ink, fontFamily: theme.fontBold, fontSize: 15 },
  status: { color: theme.blue, fontFamily: theme.fontBold, fontSize: 10 },
  meta: { color: theme.muted, fontFamily: theme.fontRegular, fontSize: 12 },
  checked: { color: theme.blue, fontFamily: theme.fontBold, fontSize: 12 },
});

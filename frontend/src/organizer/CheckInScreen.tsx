import React, { useCallback, useState } from 'react';
import Ionicons from '@expo/vector-icons/Ionicons';
import { useFocusEffect } from 'expo-router';
import { Pressable, StyleSheet, Text, TextInput, View } from 'react-native';
import { useAuth } from '../auth/AuthProvider';
import { theme } from '../theme';
import { checkInParticipant, getEventParticipants, getOrganizerEvent, getParticipationSummary,
  organizerError, type ParticipantRosterItem, type ParticipationSummary } from './api';
import { ActionButton, ErrorNotice, Header, LargeHeading, Loading, OrganizerShell } from './Components';

export function CheckInScreen({ id }: { id: number }) {
  const { state } = useAuth();
  const token = state.kind === 'signedIn' ? state.stored.token : '';
  const [people, setPeople] = useState<ParticipantRosterItem[]>([]);
  const [stats, setStats] = useState<ParticipationSummary | null>(null);
  const [published, setPublished] = useState(false);
  const [query, setQuery] = useState('');
  const [selected, setSelected] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const load = useCallback(async () => {
    setLoading(true); setError(null);
    try {
      const [item, roster, summary] = await Promise.all([
        getOrganizerEvent(id, token), getEventParticipants(id, token), getParticipationSummary(id, token),
      ]);
      setPublished(item.status === 'published'); setPeople(roster.items); setStats(summary);
    } catch (failure) { setError(organizerError(failure)); }
    finally { setLoading(false); }
  }, [id, token]);
  useFocusEffect(useCallback(() => { void load(); }, [load]));
  const confirmed = people.filter(person => person.status === 'confirmed');
  const visible = confirmed.filter(person => `${person.full_name || ''} ${person.registration_id}`.toLowerCase().includes(query.toLowerCase().trim()));
  const chosen = visible.find(person => person.participant_id === selected && !person.checked_in_at);
  const mark = async () => {
    if (!chosen || busy || !published) return;
    setBusy(true); setError(null);
    try {
      await checkInParticipant(id, chosen.participant_id, token);
      setSelected(null);
      const [roster, summary] = await Promise.all([getEventParticipants(id, token), getParticipationSummary(id, token)]);
      setPeople(roster.items); setStats(summary);
    } catch (failure) { setError(organizerError(failure)); }
    finally { setBusy(false); }
  };
  return <OrganizerShell>
    <Header title="Check-in participants" subtitle="Record attendance at the event venue." back />
    {loading ? <Loading /> : !stats ? <ErrorNotice message={error || 'Check-in unavailable.'} retry={() => void load()} /> : <>
      <View style={styles.stats}>
        <View style={styles.stat}><Text style={styles.number}>{stats.checked_in}</Text><Text style={styles.meta}>Checked in</Text></View>
        <View style={styles.stat}><Text style={styles.number}>{Math.max(0, stats.confirmed - stats.checked_in)}</Text><Text style={styles.meta}>Not checked in</Text></View>
      </View>
      <LargeHeading>Participants</LargeHeading>
      <View style={styles.search}><Text style={styles.searchLabel}>Search participants</Text>
        <TextInput value={query} onChangeText={value => { setQuery(value); setSelected(null); }} placeholder="Name / registration ID" placeholderTextColor={theme.muted}
          accessibilityLabel="Search participants" style={styles.input} /></View>
      <View style={styles.list}>{visible.length ? visible.map(person => {
        const checked = !!person.checked_in_at;
        const active = selected === person.participant_id && !checked;
        return <Pressable key={person.registration_id} accessibilityRole="button" disabled={checked || !published || busy}
          accessibilityState={{ selected: active, disabled: checked || !published || busy }}
          onPress={() => setSelected(active ? null : person.participant_id)}
          style={({ pressed }) => [styles.row, active && styles.active, pressed && styles.pressed]}>
          <View style={styles.person}><Text style={styles.name}>{person.full_name?.trim() || `Participant #${person.registration_id}`}</Text>
          <Text style={styles.meta}>REG-{person.registration_id} · {checked ? 'Checked in' : active ? 'Selected' : 'Not yet checked in'}</Text></View>
          <Ionicons name={checked || active ? 'checkmark-circle' : 'ellipse-outline'} size={24}
            color={checked || active ? theme.blue : theme.muted}/>
        </Pressable>;
      }) : <Text style={styles.meta}>No confirmed participants match your search.</Text>}</View>
      <ActionButton label="Mark as attended" onPress={() => void mark()} busy={busy} disabled={!chosen || !published} />
      <ErrorNotice message={error} retry={() => void load()} />
    </>}
  </OrganizerShell>;
}
const styles = StyleSheet.create({
  search: { height: 66, backgroundColor: theme.surface, borderRadius: 16, borderWidth: 1,
    borderColor: theme.border, paddingHorizontal: 16, paddingVertical: 10, gap: 5 },
  searchLabel: { color: theme.muted, fontSize: 12, fontFamily: theme.fontRegular },
  input: { flex: 1, padding: 0, fontFamily: theme.fontRegular, fontSize: 13, color: theme.ink },
  stats: { flexDirection: 'row', gap: 15 },
  stat: { flex: 1, height: 82, borderRadius: 16, borderWidth: 1, borderColor: theme.border,
    padding: 16, justifyContent: 'center', gap: 4, backgroundColor: theme.surface },
  number: { fontFamily: theme.fontBold, color: theme.blue, fontSize: 26 },
  meta: { fontFamily: theme.fontRegular, color: theme.muted, fontSize: 12, lineHeight: 17 },
  list: { gap: 10 },
  row: { minHeight: 62, borderRadius: 16, borderWidth: 1, borderColor: theme.border,
    padding: 16, gap: 12, backgroundColor: theme.surface, flexDirection: 'row', alignItems: 'center' },
  person: { flex: 1, gap: 5 }, pressed: { opacity: 0.75 },
  active: { backgroundColor: theme.paleBlue, borderWidth: 2, padding: 15 },
  name: { color: theme.ink, fontFamily: theme.fontBold, fontSize: 13 },
});

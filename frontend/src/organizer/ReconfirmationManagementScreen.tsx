import React, { useCallback, useState } from 'react';
import { useFocusEffect } from 'expo-router';
import { StyleSheet, Text, View } from 'react-native';
import { useAuth } from '../auth/AuthProvider';
import { request } from '../api/client';
import { theme } from '../theme';
import { getOrganizerEvent, getParticipationSummary, organizerError, wibDate, wibTime,
  type OrganizerEvent, type ParticipationSummary } from './api';
import { ActionButton, ErrorNotice, Header, LargeHeading, Loading, OrganizerShell } from './Components';

export function ReconfirmationManagementScreen({ id }: { id: number }) {
  const { state } = useAuth();
  const token = state.kind === 'signedIn' ? state.stored.token : '';
  const [event, setEvent] = useState<OrganizerEvent | null>(null);
  const [stats, setStats] = useState<ParticipationSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const load = useCallback(async () => {
    setLoading(true); setError(null);
    try {
      const [item, summary] = await Promise.all([getOrganizerEvent(id, token), getParticipationSummary(id, token)]);
      setEvent(item); setStats(summary);
    } catch (failure) { setError(organizerError(failure)); }
    finally { setLoading(false); }
  }, [id, token]);
  useFocusEffect(useCallback(() => { void load(); }, [load]));
  const remind = async () => {
    if (busy) return;
    setBusy(true); setError(null); setResult(null);
    try {
      const response = await request<{ eligible: number; created: number }>(`/api/events/${id}/reconfirmation-reminders`, { method: 'POST', token });
      setResult(response.created ? `${response.created} reminder(s) sent in the app.` : 'No new reminders needed; previously sent reminders are not duplicated.');
      setStats(await getParticipationSummary(id, token));
    } catch (failure) { setError(organizerError(failure)); }
    finally { setBusy(false); }
  };
  return <OrganizerShell>
    <Header title="Reconfirmation" subtitle="Understand participants’ attendance plans." back />
    {loading ? <Loading /> : !event || !stats ? <ErrorNotice message={error || 'Summary unavailable.'} retry={() => void load()} /> : <>
      <View style={styles.card}><Text style={styles.title}>{event.title}</Text>
        <Text style={styles.meta}>{wibDate(event.starts_at)} · {wibTime(event.starts_at)}</Text></View>
      <LargeHeading>Responses</LargeHeading>
      <View style={styles.stats}>
        <View style={styles.stat}><Text style={styles.number}>{stats.reconfirmed_attending}</Text><Text style={styles.meta}>Attending</Text></View>
        <View style={styles.stat}><Text style={styles.number}>{stats.reconfirmation_unanswered}</Text><Text style={styles.meta}>No response</Text></View>
      </View>
      <View style={styles.card}><Text style={styles.title}>Reconfirmation policy</Text>
        <Text style={styles.meta}>No response does not automatically cancel a reserved spot.</Text></View>
      <ActionButton label="Request reconfirmation" busy={busy} disabled={event.status !== 'published' || stats.reconfirmation_unanswered <= 0}
        onPress={() => void remind()} />
      {result ? <Text style={styles.notice}>{result}</Text> : null}
      <ErrorNotice message={error} retry={() => void load()} />
    </>}
  </OrganizerShell>;
}
const styles = StyleSheet.create({
  card: { backgroundColor: theme.surface, borderWidth: 1, borderColor: theme.border, borderRadius: 16,
    padding: 16, gap: 8 },
  title: { color: theme.ink, fontFamily: theme.fontBold, fontSize: 13 },
  meta: { color: theme.muted, fontFamily: theme.fontRegular, fontSize: 12, lineHeight: 18 },
  stats: { flexDirection: 'row', gap: 15 },
  stat: { flex: 1, borderWidth: 1, borderColor: theme.border, borderRadius: 16,
    padding: 16, height: 82, justifyContent: 'center', gap: 4, backgroundColor: theme.surface },
  number: { fontSize: 26, fontFamily: theme.fontBold, color: theme.blue },
  notice: { color: theme.blue, fontFamily: theme.fontRegular, fontSize: 12 },
});

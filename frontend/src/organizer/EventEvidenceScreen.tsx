import React, { useCallback, useState } from 'react';
import { useFocusEffect, useRouter } from 'expo-router';
import { StyleSheet, Text, View } from 'react-native';
import { useAuth } from '../auth/AuthProvider';
import { request } from '../api/client';
import { theme } from '../theme';
import { getOrganizerEvent, organizerError, wibDate, type OrganizerEvent } from './api';
import { ActionButton, ErrorNotice, Header, Loading, OrganizerShell } from './Components';

type Evidence = {
  event_title: string; total_registrations: number; checked_in: number;
  interests: { prompt: string; suppressed: boolean; respondents: number | null;
    option_counts: Record<string, number> | null }[];
};
export function EventEvidenceScreen({ id }: { id: number }) {
  const router = useRouter();
  const { state } = useAuth();
  const token = state.kind === 'signedIn' ? state.stored.token : '';
  const [event, setEvent] = useState<OrganizerEvent | null>(null);
  const [evidence, setEvidence] = useState<Evidence | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const load = useCallback(async () => {
    setLoading(true); setError(null);
    try {
      const [item, data] = await Promise.all([
        getOrganizerEvent(id, token), request<Evidence>(`/api/events/${id}/audience-evidence`, { token }),
      ]);
      setEvent(item); setEvidence(data);
    } catch (failure) { setError(organizerError(failure)); }
    finally { setLoading(false); }
  }, [id, token]);
  useFocusEffect(useCallback(() => { void load(); }, [load]));
  return <OrganizerShell>
    <Header title="Event evidence" subtitle="Aggregated summary for evaluation and partners." back />
    {loading ? <Loading /> : !evidence || !event ? <ErrorNotice message={error || 'Evidence unavailable.'} retry={() => void load()} /> : <>
      <View style={styles.mainCard}><Text style={styles.event}>{evidence.event_title}</Text>
        <Text style={styles.meta}>Event period: {wibDate(event.starts_at)}</Text>
        <Text style={styles.highlight}>{evidence.total_registrations} registrations · {evidence.checked_in} check-ins</Text>
      </View>
      <View style={styles.card}><Text style={styles.heading}>Confirmed data</Text>
        <Text style={styles.meta}>Registrations are not the same as attendance.</Text></View>
      <View style={styles.card}><Text style={styles.heading}>Interest responses</Text>
        <Text style={styles.meta}>Distribution is shown only when respondent numbers are sufficient.</Text>
        {evidence.interests.map((interest, index) => <View key={`${interest.prompt}-${index}`} style={styles.detail}>
          <Text style={styles.heading}>{interest.prompt}</Text>
          <Text style={styles.meta}>{interest.suppressed || !interest.option_counts ? 'Responses suppressed to protect participant privacy.' :
            Object.entries(interest.option_counts).map(([label, count]) => `${label}: ${count}`).join(' · ')}</Text>
        </View>)}
      </View>
      <ActionButton label="Back to Insights" onPress={() => router.back()} />
    </>}
  </OrganizerShell>;
}
const styles = StyleSheet.create({
  mainCard: { backgroundColor: theme.surface, borderColor: theme.border, borderWidth: 1,
    borderRadius: 16, padding: 16, gap: 6 },
  event: { color: theme.ink, fontFamily: theme.fontBold, fontSize: 18 },
  highlight: { color: theme.blue, fontFamily: theme.fontBold, fontSize: 14 },
  meta: { color: theme.muted, fontFamily: theme.fontRegular, fontSize: 12, lineHeight: 18 },
  card: { backgroundColor: theme.surface, borderColor: theme.border, borderWidth: 1,
    borderRadius: 16, padding: 16, gap: 7 },
  heading: { color: theme.ink, fontFamily: theme.fontBold, fontSize: 13 },
  detail: { gap: 7, paddingTop: 8 },
});

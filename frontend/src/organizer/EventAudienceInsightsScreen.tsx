import React, { useCallback, useState } from 'react';
import { useFocusEffect, useRouter } from 'expo-router';
import { StyleSheet, Text, View } from 'react-native';
import { useAuth } from '../auth/AuthProvider';
import { request } from '../api/client';
import { theme } from '../theme';
import { organizerError } from './api';
import { ActionButton, ErrorNotice, Header, LargeHeading, Loading, OrganizerShell } from './Components';

type AudienceSummary = {
  event_title: string; total_registrations: number; confirmed: number; cancelled: number;
  checked_in: number; attendance_eligible: number; attendance_rate_percent: number | null;
};
export function EventAudienceInsightsScreen({ id }: { id: number }) {
  const router = useRouter();
  const { state } = useAuth();
  const token = state.kind === 'signedIn' ? state.stored.token : '';
  const [data, setData] = useState<AudienceSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const load = useCallback(async () => {
    setLoading(true); setError(null);
    try { setData(await request<AudienceSummary>(`/api/events/${id}/audience-summary`, { token })); }
    catch (failure) { setError(organizerError(failure)); }
    finally { setLoading(false); }
  }, [id, token]);
  useFocusEffect(useCallback(() => { void load(); }, [load]));
  return <OrganizerShell>
    <Header title="Audience Insights" subtitle="Audience data for evaluation and partner reporting." back />
    {loading ? <Loading /> : !data ? <ErrorNotice message={error || 'Insights unavailable.'} retry={() => void load()} /> : <>
      <LargeHeading>Participation overview</LargeHeading>
      <View style={styles.grid}>
        {([
          ['Registrations', data.total_registrations], ['Checked in', data.checked_in],
          ['Cancelled', data.cancelled], ['Confirmed', data.confirmed],
        ] as const).map(([label, value]) => <View key={label} style={styles.stat}>
          <Text style={styles.number}>{value}</Text><Text style={styles.meta}>{label}</Text>
        </View>)}
      </View>
      <LargeHeading>Event insights</LargeHeading>
      <View style={styles.card}><Text style={styles.title}>Attendance rate</Text>
        <Text style={styles.meta}>{data.attendance_rate_percent === null ? 'Not available yet' : `${data.attendance_rate_percent.toFixed(1)}% of eligible participants checked in`}</Text></View>
      <View style={styles.card}><Text style={styles.title}>Interest distribution</Text>
        <Text style={styles.meta}>Only voluntary responses are shown in aggregate.</Text></View>
      <ActionButton label="View event summary" onPress={() => router.push({
        pathname: '/organizer-event/evidence/[id]', params: { id: String(id) },
      })} />
    </>}
  </OrganizerShell>;
}
const styles = StyleSheet.create({
  grid: { flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'space-between', rowGap: 15 },
  stat: { width: '48%', height: 82, backgroundColor: theme.surface, borderWidth: 1, borderColor: theme.border,
    borderRadius: 16, padding: 16, justifyContent: 'center', gap: 5 },
  number: { fontFamily: theme.fontBold, color: theme.blue, fontSize: 26 },
  meta: { fontFamily: theme.fontRegular, color: theme.muted, fontSize: 12, lineHeight: 18 },
  title: { fontFamily: theme.fontBold, color: theme.ink, fontSize: 13 },
  card: { padding: 16, borderWidth: 1, borderColor: theme.border, borderRadius: 16,
    gap: 8, backgroundColor: theme.surface },
});

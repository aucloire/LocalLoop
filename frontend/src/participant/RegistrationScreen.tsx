import React, { useCallback, useState } from 'react';
import { useFocusEffect, useLocalSearchParams, useRouter } from 'expo-router';
import { ActivityIndicator, StyleSheet, Text, View } from 'react-native';
import { useAuth } from '../auth/AuthProvider';
import { userFacingError } from '../api/client';
import { ErrorMessage, PrimaryButton } from '../ui/Elements';
import { theme } from '../theme';
import { ChoiceRow, EmptyState, ErrorState, EventSummaryRow, ParticipantShell, ScreenHeaderBack } from './Components';
import { createRegistration, fetchEvent, type Event } from './api';

export function RegistrationScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const eventId = Number(id);
  const router = useRouter();
  const { state } = useAuth();
  const token = state.kind === 'signedIn' ? state.stored.token : '';
  const name = state.kind === 'signedIn' ? state.profile.full_name || state.profile.email : '';
  const [event, setEvent] = useState<Event | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [consent, setConsent] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const load = useCallback(async () => {
    if (!Number.isSafeInteger(eventId) || eventId < 1) { setError('Invalid activity ID.'); setLoading(false); return; }
    setLoading(true); setError(null);
    try { setEvent(await fetchEvent(eventId)); }
    catch (failure) { setError(userFacingError(failure)); }
    finally { setLoading(false); }
  }, [eventId]);
  useFocusEffect(useCallback(() => { void load(); }, [load]));
  async function submit() {
    if (busy || !event || !token) return;
    setBusy(true); setError(null);
    try {
      const result = await createRegistration(eventId, token, consent);
      router.replace({ pathname: '/registration-result', params: { status: result.status, eventId: String(eventId), registrationId: String(result.id), title: event.title } });
    } catch (failure) { setError(userFacingError(failure)); }
    finally { setBusy(false); }
  }
  return <ParticipantShell>
    <ScreenHeaderBack title="Event registration" subtitle="Complete your details to secure a spot." />
    {loading ? <ActivityIndicator color={theme.blue}/> : event ? <>
      <EventSummaryRow event={event} />
      <View style={styles.accountName}><Text style={styles.label}>Participant name</Text><Text style={styles.value}>{name}</Text></View>
      <View style={styles.info}><Text style={styles.label}>Interest questions (optional)</Text>
        <Text style={styles.value}>Optional interest questions aren't available for this activity yet.</Text></View>
      <ChoiceRow title="Data usage consent" subtitle="Interest responses are used only in aggregate"
        chosen={consent} onPress={() => setConsent(!consent)} />
      <ErrorMessage message={error} />
      <PrimaryButton label="Confirm registration" onPress={() => void submit()} busy={busy} disabled={!event || !token} />
      {event.waitlist_enabled && <Text style={styles.helper}>If this activity is full, your registration may join its waitlist.</Text>}
    </> : error ? <ErrorState message={error} retry={() => void load()}/> : <EmptyState message="Activity not found."/>}
  </ParticipantShell>;
}
const styles = StyleSheet.create({
  accountName: { minHeight: 66, borderWidth: 1, borderColor: theme.border, backgroundColor: theme.surface, borderRadius: 16,
    paddingHorizontal: 16, paddingVertical: 12, gap: 7 },
  info: { minHeight: 66, borderWidth: 1, borderColor: theme.border, backgroundColor: theme.surface, borderRadius: 16,
    paddingHorizontal: 16, paddingVertical: 12, gap: 7 },
  label: { fontFamily: theme.fontRegular, color: theme.muted, fontSize: 13 },
  value: { fontFamily: theme.fontRegular, color: theme.ink, fontSize: 14 },
  helper: { color: theme.muted, fontFamily: theme.fontRegular, fontSize: 12 },
});

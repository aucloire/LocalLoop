import React, { useCallback, useState } from 'react';
import { useFocusEffect, useLocalSearchParams, useRouter } from 'expo-router';
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from 'react-native';
import { useAuth } from '../auth/AuthProvider';
import { request, userFacingError } from '../api/client';
import { theme } from '../theme';
import { cancelRegistration, type MyRegistration } from './api';
import { EmptyState, ErrorState, ParticipantShell, ScreenHeaderBack } from './Components';

export function CancelRegistrationScreen() {
  const router = useRouter();
  const { id } = useLocalSearchParams<{ id: string }>();
  const registrationId = Number(id);
  const { state } = useAuth();
  const token = state.kind === 'signedIn' ? state.stored.token : '';
  const [registration, setRegistration] = useState<MyRegistration | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const load = useCallback(async () => {
    if (!Number.isSafeInteger(registrationId) || registrationId < 1) { setError('Invalid registration ID.'); setLoading(false); return; }
    setLoading(true); setError(null);
    try { setRegistration(await request<MyRegistration>(`/api/registrations/me/${registrationId}`, { token })); }
    catch (failure) { setError(userFacingError(failure)); }
    finally { setLoading(false); }
  }, [registrationId, token]);
  useFocusEffect(useCallback(() => { void load(); }, [load]));
  async function confirm() {
    if (!registration || registration.status === 'cancelled' || busy) return;
    setBusy(true); setError(null);
    try { await cancelRegistration(registration.event_id, token); router.replace('/my-events'); }
    catch (failure) { setError(userFacingError(failure)); }
    finally { setBusy(false); }
  }
  return <ParticipantShell>
    <ScreenHeaderBack title="Cancel registration?" subtitle="This action is separate from attendance reconfirmation." />
    {loading ? <ActivityIndicator color={theme.blue}/> : registration ? <>
      <View style={styles.warning}>
        <View style={styles.accent}/>
        <Text style={styles.heading}>Are you sure you want to cancel?</Text>
        <Text style={styles.event}>{registration.event_title}</Text>
        <Text style={styles.detail}>{registration.status === 'waitlisted'
          ? 'You will leave the waitlist.' : 'Your confirmed spot will be released.'}</Text>
        <Text style={styles.detail}>If a waitlist exists, the next eligible person may receive an offer.</Text>
        <View style={styles.actions}>
          <Pressable style={styles.keep} accessibilityRole="button" disabled={busy} onPress={() => router.back()}>
            <Text style={styles.keepText}>Keep registration</Text></Pressable>
          <Pressable style={styles.destructive} accessibilityRole="button" disabled={busy || registration.status === 'cancelled'}
            accessibilityState={{ disabled: busy || registration.status === 'cancelled', busy }} onPress={() => void confirm()}>
            {busy ? <ActivityIndicator color="#FFFFFF"/> : <Text style={styles.destructiveText}>Yes, cancel registration</Text>}
          </Pressable>
        </View>
      </View>
      <View style={styles.info}><Text style={styles.infoHeading}>Important distinction</Text>
        <Text style={styles.infoBody}>Not attending updates your response. Cancellation releases your spot.</Text>
      </View>
      {error ? <ErrorState message={error} retry={() => void load()} /> : null}
    </> : error ? <ErrorState message={error} retry={() => void load()} /> : <EmptyState message="Registration not found."/>}
  </ParticipantShell>;
}
const styles = StyleSheet.create({
  warning: { borderRadius: 22, borderWidth: 1, borderColor: theme.border, backgroundColor: theme.surface,
    paddingTop: 21, paddingHorizontal: 20, paddingBottom: 27, gap: 8 },
  accent: { height: 6, backgroundColor: '#F77279', borderRadius: 3, marginBottom: 8, marginHorizontal: 3 },
  heading: { fontFamily: theme.fontBold, color: theme.ink, fontSize: 18, lineHeight: 22, marginBottom: 10 },
  event: { fontFamily: theme.fontBold, color: theme.blue, fontSize: 13 },
  detail: { fontFamily: theme.fontRegular, color: theme.muted, fontSize: 13, lineHeight: 19 },
  actions: { gap: 15, marginTop: 8 },
  keep: { height: 48, backgroundColor: theme.paleBlue, borderWidth: 1, borderColor: theme.border,
    borderRadius: 24, alignItems: 'center', justifyContent: 'center' },
  keepText: { color: theme.blue, fontSize: 14, fontFamily: theme.fontBold },
  destructive: { height: 48, backgroundColor: '#C64152', borderWidth: 1, borderColor: theme.border,
    borderRadius: 24, alignItems: 'center', justifyContent: 'center' },
  destructiveText: { color: '#FFFFFF', fontSize: 14, fontFamily: theme.fontBold },
  info: { backgroundColor: theme.yellow, borderWidth: 1, borderColor: theme.border,
    borderRadius: 16, padding: 16, gap: 8 },
  infoHeading: { color: theme.blue, fontSize: 13, fontFamily: theme.fontBold },
  infoBody: { color: theme.ink, fontSize: 12, fontFamily: theme.fontRegular, lineHeight: 18 },
});

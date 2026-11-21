import React, { useCallback, useState } from 'react';
import { useFocusEffect, useLocalSearchParams, useRouter } from 'expo-router';
import { ActivityIndicator, Alert, Pressable, StyleSheet, Text, View } from 'react-native';
import { useAuth } from '../auth/AuthProvider';
import { request, userFacingError } from '../api/client';
import { theme } from '../theme';
import { PrimaryButton } from '../ui/Elements';
import { cancelRegistration, type MyRegistration } from './api';
import { EmptyState, ErrorState, ParticipantShell, ScreenHeaderBack } from './Components';

export function ParticipationScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const registrationId = Number(id);
  const router = useRouter();
  const { state } = useAuth();
  const token = state.kind === 'signedIn' ? state.stored.token : '';
  const [registration, setRegistration] = useState<MyRegistration | null>(null);
  const [busy, setBusy] = useState(true);
  const [changing, setChanging] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const load = useCallback(async () => {
    if (!token || !Number.isSafeInteger(registrationId) || registrationId < 1) {
      setError('Invalid registration ID.'); setBusy(false); return;
    }
    setBusy(true); setError(null);
    try { setRegistration(await request<MyRegistration>(`/api/registrations/me/${registrationId}`, { token })); }
    catch (failure) { setError(userFacingError(failure)); }
    finally { setBusy(false); }
  }, [registrationId, token]);
  useFocusEffect(useCallback(() => { void load(); }, [load]));
  async function cancel() {
    if (!registration || changing) return;
    setChanging(true); setError(null);
    try { await cancelRegistration(registration.event_id, token); router.replace('/my-events'); }
    catch (failure) { setError(userFacingError(failure)); }
    finally { setChanging(false); }
  }
  const askCancel = () => Alert.alert('Cancel registration?', 'Your registration will be cancelled. This action may free a spot for another participant.', [
    { text: 'Keep registration', style: 'cancel' },
    { text: 'Cancel registration', style: 'destructive', onPress: () => void cancel() },
  ]);
  return <ParticipantShell>
    <ScreenHeaderBack title="My Participation" subtitle="View your status and participation options." />
    {busy ? <ActivityIndicator color={theme.blue}/> : registration ? <>
      <View style={styles.card}>
        <View style={[styles.badge, { backgroundColor: registration.status === 'waitlisted' ? theme.yellow : theme.paleBlue }]}>
          <Text style={styles.badgeText}>{registration.status === 'waitlisted' ? 'Waitlisted' : registration.status === 'cancelled' ? 'Cancelled' : 'Confirmed'}</Text>
        </View>
        <Text style={styles.title}>{registration.event_title}</Text>
        <Text style={styles.body}>Registration ID: {registration.id}</Text>
        <Text style={styles.body}>{registration.status === 'confirmed' ? 'You have a confirmed spot for this event.' : registration.status === 'waitlisted' ? 'You are waiting for an available spot.' : 'This registration has been cancelled.'}</Text>
      </View>
      {registration.status === 'confirmed' && <>
        <Pressable style={styles.row} onPress={() => router.push({ pathname: '/reconfirmation/[id]', params: { id: String(registration.id) } })} accessibilityRole="button">
          <Text style={styles.rowTitle}>Reconfirm attendance</Text>
          <Text style={styles.body}>{registration.reconfirmation_intent ? `Your response: ${registration.reconfirmation_intent}` : 'Set your attendance plan'}</Text>
        </Pressable>
        <View style={styles.row}><Text style={styles.rowTitle}>Check-in</Text>
          <Text style={styles.body}>{registration.checked_in_at ? 'Checked in' : 'Not open yet'}</Text></View>
      </>}
      {registration.status !== 'cancelled' ? <Pressable style={({ pressed }) => [styles.cancel, changing && styles.cancelDisabled, pressed && !changing && styles.cancelPressed]} onPress={askCancel} disabled={changing} accessibilityRole="button" accessibilityState={{ disabled: changing, busy: changing }}>
        <Text style={styles.cancelText}>{changing ? 'Cancelling…' : 'Cancel registration'}</Text></Pressable> : null}
      {error ? <ErrorState message={error} retry={() => void load()}/> : null}
    </> : error ? <ErrorState message={error} retry={() => void load()}/> : <EmptyState message="Registration not found."/>}
  </ParticipantShell>;
}
const styles = StyleSheet.create({
  card: { backgroundColor: theme.surface, borderWidth: 1, borderColor: theme.border, borderRadius: 17, padding: 16, gap: 14 },
  badge: { alignSelf: 'flex-start', borderWidth: 1, borderColor: theme.border, borderRadius: 13, paddingHorizontal: 12, paddingVertical: 7 },
  badgeText: { fontFamily: theme.fontBold, color: theme.blue, fontSize: 11 },
  title: { fontFamily: theme.fontBold, color: theme.ink, fontSize: 18, lineHeight: 23 },
  body: { fontFamily: theme.fontRegular, color: theme.muted, fontSize: 13, lineHeight: 17 },
  row: { backgroundColor: theme.surface, borderWidth: 1, borderColor: theme.border, borderRadius: 17, minHeight: 62, padding: 16, gap: 6 },
  rowTitle: { fontFamily: theme.fontBold, color: theme.ink, fontSize: 13 },
  cancel: { height: 50, backgroundColor: '#C64152', borderRadius: 25, borderWidth: 1, borderColor: theme.border, alignItems: 'center', justifyContent: 'center' },
  cancelText: { color: '#FFFFFF', fontFamily: theme.fontBold, fontSize: 14 },
  cancelDisabled: { backgroundColor: '#C6D3DB', borderColor: '#C6D3DB' },
  cancelPressed: { opacity: 0.78 },
});

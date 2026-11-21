import React, { useCallback, useState } from 'react';
import { useFocusEffect, useLocalSearchParams, useRouter } from 'expo-router';
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from 'react-native';
import { useAuth } from '../auth/AuthProvider';
import { request, userFacingError } from '../api/client';
import { theme } from '../theme';
import { PrimaryButton } from '../ui/Elements';
import { ErrorState, ParticipantShell, ScreenHeaderBack } from './Components';
import { formatEventDate, eventTime, type MyRegistration } from './api';
type Intent = 'attending' | 'not_attending' | 'unsure';
const options: { value: Intent; label: string; color: string }[] = [
  { value: 'attending', label: 'I will attend', color: '#D8F3DE' },
  { value: 'not_attending', label: 'Not attending', color: theme.palePink },
  { value: 'unsure', label: 'Unsure', color: theme.paleBlue },
];
export function ReconfirmationScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const registrationId = Number(id);
  const router = useRouter();
  const { state } = useAuth();
  const token = state.kind === 'signedIn' ? state.stored.token : '';
  const [registration, setRegistration] = useState<MyRegistration | null>(null);
  const [intent, setIntent] = useState<Intent>('attending');
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const load = useCallback(async () => {
    setLoading(true); setError(null);
    try {
      const v = await request<MyRegistration>(`/api/registrations/me/${registrationId}`, { token });
      setRegistration(v); if (v.reconfirmation_intent) setIntent(v.reconfirmation_intent);
    } catch (failure) { setError(userFacingError(failure)); }
    finally { setLoading(false); }
  }, [registrationId, token]);
  useFocusEffect(useCallback(() => { void load(); }, [load]));
  async function save() {
    if (!registration || busy || registration.status !== 'confirmed') return;
    setBusy(true); setError(null);
    try {
      await request(`/api/events/${registration.event_id}/reconfirmation/me`, { method: 'PATCH', token, body: { intent } });
      router.back();
    } catch (failure) { setError(userFacingError(failure)); }
    finally { setBusy(false); }
  }
  return <ParticipantShell>
    <ScreenHeaderBack title="Attendance reconfirmation" subtitle="Are you still planning to attend?" />
    {loading ? <ActivityIndicator color={theme.blue} /> : registration ? <>
      <View style={styles.event}><Text style={styles.eventTitle}>{registration.event_title}</Text>
        <Text style={styles.detail}>{formatEventDate(registration.event_starts_at, { weekday: 'short' })} · {eventTime(registration.event_starts_at)}</Text></View>
      <View style={styles.choices}><Text style={styles.choicesTitle}>What is your attendance plan?</Text>
        {options.map(option => <Pressable key={option.value} style={[styles.choice, { backgroundColor: option.color }, intent === option.value && styles.chosen]}
          accessibilityRole="radio" accessibilityState={{ selected: intent === option.value }} onPress={() => setIntent(option.value)}>
          <Text style={styles.choiceText}>{option.label}</Text></Pressable>)}
      </View>
      <PrimaryButton label="Save response" onPress={() => void save()} busy={busy} disabled={registration.status !== 'confirmed'}/>
      <Text style={styles.hint}>Your registration stays active unless you cancel separately.</Text>
      <Text style={styles.note}>To cancel your registration, use Cancel Registration in My Participation. Not attending is not cancellation.</Text>
      {error && <ErrorState message={error} retry={() => void load()}/>}
    </> : error ? <ErrorState message={error} retry={() => void load()}/> : null}
  </ParticipantShell>;
}
const styles = StyleSheet.create({
  event: { backgroundColor: theme.surface, borderWidth: 1, borderRadius: 17, borderColor: theme.border, padding: 16, gap: 10 },
  eventTitle: { fontFamily: theme.fontBold, color: theme.ink, fontSize: 13 },
  detail: { fontFamily: theme.fontRegular, color: theme.muted, fontSize: 12 },
  choices: { backgroundColor: theme.surface, borderWidth: 1, borderRadius: 17, borderColor: theme.border, padding: 15, gap: 15 },
  choicesTitle: { fontFamily: theme.fontBold, color: theme.ink, fontSize: 14 },
  choice: { borderRadius: 13, height: 39, justifyContent: 'center', paddingHorizontal: 13 },
  chosen: { borderWidth: 2, borderColor: theme.blue },
  choiceText: { fontFamily: theme.fontBold, color: theme.ink, fontSize: 13 },
  hint: { fontFamily: theme.fontRegular, color: theme.muted, fontSize: 13 },
  note: { fontFamily: theme.fontRegular, color: theme.muted, fontSize: 11, lineHeight: 19 },
});

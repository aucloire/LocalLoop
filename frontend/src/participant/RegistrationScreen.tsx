import React, { useCallback, useRef, useState } from 'react';
import { useFocusEffect, useLocalSearchParams, useRouter } from 'expo-router';
import Ionicons from '@expo/vector-icons/Ionicons';
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from 'react-native';
import { useAuth } from '../auth/AuthProvider';
import { ApiError, userFacingError } from '../api/client';
import { ErrorMessage, PrimaryButton } from '../ui/Elements';
import { theme } from '../theme';
import { ChoiceRow, EmptyState, ErrorState, EventSummaryRow, ParticipantShell, ScreenHeaderBack } from './Components';
import { createRegistration, fetchEvent, fetchInterestQuestions, selectedInterestAnswers, type Event, type InterestQuestion } from './api';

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
  const submitting = useRef(false);
  const [questions, setQuestions] = useState<InterestQuestion[]>([]);
  const [questionError, setQuestionError] = useState(false);
  const [selections, setSelections] = useState<Record<number, string>>({});
  const [consent, setConsent] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);
  const retry = () => setAttempt(value => value + 1);
  useFocusEffect(useCallback(() => {
    let active = true;
    setEvent(null); setQuestions([]); setSelections({}); setConsent(false);
    setQuestionError(false); setError(null); setLoading(true);
    if (!Number.isSafeInteger(eventId) || eventId < 1) {
      setError('Invalid activity ID.'); setLoading(false);
      return () => { active = false; };
    }
    void Promise.allSettled([fetchEvent(eventId), fetchInterestQuestions(eventId)]).then(([details, questionnaire]) => {
      if (!active) return;
      if (details.status === 'fulfilled') setEvent(details.value);
      else setError(userFacingError(details.reason));
      if (questionnaire.status === 'fulfilled') {
        setQuestions(questionnaire.value.items.filter(question => question.event_id === eventId));
      } else setQuestionError(true);
      setLoading(false);
    });
    return () => { active = false; };
  }, [eventId, token, attempt]));
  const selected = selectedInterestAnswers(eventId, questions, selections, true);
  async function submit() {
    if (submitting.current || busy || loading || !event || event.id !== eventId || !token) return;
    submitting.current = true; setBusy(true); setError(null);
    try {
      const result = await createRegistration(eventId, token, consent, questions, selections);
      router.replace({ pathname: '/registration-result', params: { status: result.status, eventId: String(eventId), registrationId: String(result.id), title: event.title } });
    } catch (failure) {
      setError(failure instanceof ApiError && failure.status === 409 ? failure.message : userFacingError(failure));
    } finally { submitting.current = false; setBusy(false); }
  }
  function toggleAnswer(questionId: number, option: string) {
    if (submitting.current) return;
    setSelections(previous => {
      const next = { ...previous };
      if (next[questionId] === option) delete next[questionId];
      else next[questionId] = option;
      return next;
    });
  }
  return <ParticipantShell>
    <ScreenHeaderBack title="Event registration" subtitle="Complete your details to secure a spot." />
    {loading ? <ActivityIndicator color={theme.blue}/> : event && event.id === eventId ? <>
      <EventSummaryRow event={event} />
      <View style={styles.accountName}><Text style={styles.label}>Participant name</Text><Text style={styles.value}>{name}</Text></View>
      {questionError ? <View style={styles.info}>
        <Text style={styles.heading}>Interest questions</Text>
        <Text style={styles.helper}>Could not load optional questions. You can still register.</Text>
        <Pressable style={styles.retry} onPress={retry} disabled={busy} accessibilityRole="button">
          <Text style={styles.retryLabel}>Retry questions</Text>
        </Pressable>
      </View> : questions.length > 0 ? <>
        <Text style={styles.heading}>Interest questions (optional)</Text>
        {questions.map(question => <View key={question.id} style={styles.info}>
          <Text style={styles.prompt}>{question.prompt}</Text>
          {question.options.map(option => {
            const chosen = selections[question.id] === option;
            return <Pressable key={option} style={[styles.option, chosen && styles.selected]} disabled={busy}
              accessibilityRole="radio" accessibilityState={{ checked: chosen, disabled: busy }}
              onPress={() => toggleAnswer(question.id, option)}>
              <Text style={styles.optionLabel}>{option}</Text>
              <Ionicons name={chosen ? 'radio-button-on' : 'radio-button-off'} size={21} color={theme.blue}/>
            </Pressable>;
          })}
        </View>)}
        <ChoiceRow title="Data usage consent" subtitle="Share optional responses for aggregate audience insights."
          chosen={consent} onPress={() => { if (!submitting.current) setConsent(value => !value); }} />
        {selected.length > 0 && !consent ? <Text style={styles.helper}>Your selected answers will not be shared without consent.</Text> : null}
      </> : null}
      <ErrorMessage message={error} />
      <PrimaryButton label={selected.length && !consent ? 'Register without answers' : 'Confirm registration'} onPress={() => void submit()} busy={busy} disabled={!token || busy} />
      {event.waitlist_enabled && <Text style={styles.helper}>If this activity is full, your registration may join its waitlist.</Text>}
    </> : error ? <ErrorState message={error} retry={retry}/> : <EmptyState message="Activity not found."/>}
  </ParticipantShell>;
}
const styles = StyleSheet.create({
  accountName: { minHeight: 66, borderWidth: 1, borderColor: theme.border, backgroundColor: theme.surface, borderRadius: 16,
    paddingHorizontal: 16, paddingVertical: 12, gap: 7 },
  info: { borderWidth: 1, borderColor: theme.border, backgroundColor: theme.surface, borderRadius: 16,
    paddingHorizontal: 16, paddingVertical: 12, gap: 10 },
  heading: { fontFamily: theme.fontBold, color: theme.ink, fontSize: 16 },
  prompt: { fontFamily: theme.fontBold, color: theme.ink, fontSize: 14, lineHeight: 20 },
  option: { minHeight: 48, borderWidth: 1, borderColor: theme.border, borderRadius: 12,
    paddingHorizontal: 12, paddingVertical: 10, flexDirection: 'row', alignItems: 'center', gap: 12, backgroundColor: theme.surface },
  selected: { backgroundColor: theme.paleBlue, borderColor: theme.blue },
  optionLabel: { flex: 1, fontFamily: theme.fontRegular, color: theme.ink, fontSize: 14, lineHeight: 20 },
  retry: { minHeight: 44, borderWidth: 1, borderColor: theme.blue, borderRadius: 12, alignItems: 'center', justifyContent: 'center' },
  retryLabel: { fontFamily: theme.fontBold, color: theme.blue, fontSize: 13 },
  label: { fontFamily: theme.fontRegular, color: theme.muted, fontSize: 13 },
  value: { fontFamily: theme.fontRegular, color: theme.ink, fontSize: 14 },
  helper: { color: theme.muted, fontFamily: theme.fontRegular, fontSize: 12, lineHeight: 18 },
});

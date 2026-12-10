import React, { useCallback, useRef, useState } from 'react';
import Ionicons from '@expo/vector-icons/Ionicons';
import { useFocusEffect, useRouter } from 'expo-router';
import { Alert, Pressable, StyleSheet, Text, View } from 'react-native';
import { useAuth } from '../auth/AuthProvider';
import { theme } from '../theme';
import { cancelOrganizerEvent, eventDisplayStatus, getOrganizerEvent, organizerError, getParticipationSummary, wibDate,
  type OrganizerEvent, type ParticipationSummary } from './api';
import { canCancelPublishedEvent, validCancellationReason } from './eventForm';
import { ActionButton, ErrorNotice, Header, InfoCard, LabeledField, LargeHeading, Loading, OrganizerShell } from './Components';

const links = [
  { title: 'Participants & waitlist', detail: 'View registrations and capacity', route: 'participants' },
  { title: 'Attendance reconfirmation', detail: 'Request and track reconfirmation', route: 'reconfirmation' },
  { title: 'Check-in', detail: 'Record attendance on event day', route: 'checkin' },
  { title: 'Audience Insights', detail: 'Review registrations and attendance', route: 'audience' },
] as const;

// Keep destructive intent and its request lock local to this action.
function EventCancellation({ event, token, onCancelled }: {
  event: OrganizerEvent; token: string; onCancelled(): void;
}) {
  const [expanded, setExpanded] = useState(false);
  const [reason, setReason] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const submitting = useRef(false);
  const confirming = useRef(false);
  const active = useRef(false);
  useFocusEffect(useCallback(() => {
    active.current = true;
    return () => { active.current = false; confirming.current = false; };
  }, []));
  const perform = async () => {
    if (!active.current || submitting.current || !token || !validCancellationReason(reason)) return;
    if (!canCancelPublishedEvent(event)) { setError('This event has already started. Reopen it to check its status.'); return; }
    submitting.current = true; setBusy(true); setError(null);
    try {
      await cancelOrganizerEvent(event.id, reason, token);
      if (active.current) onCancelled();
    } catch (failure) {
      setError(`${organizerError(failure)} Reopen the event to check its status before retrying.`);
    } finally { submitting.current = false; setBusy(false); }
  };
  const confirm = () => {
    if (!active.current || submitting.current || confirming.current || !token || !validCancellationReason(reason)) return;
    confirming.current = true;
    const dismiss = () => { confirming.current = false; };
    Alert.alert('Cancel this event?',
      'This cannot be undone. Active registrations and pending seat offers will be cancelled, and affected participants will receive an in-app notification.', [
        { text: 'Keep event', style: 'cancel', onPress: dismiss },
        { text: 'Cancel event', style: 'destructive', onPress: () => { dismiss(); void perform(); } },
      ], { cancelable: true, onDismiss: dismiss });
  };
  if (!expanded) return <ActionButton label="Cancel event" kind="secondary" onPress={() => setExpanded(true)} />;
  return <View style={styles.statusCard}>
    <InfoCard title="Cancel event" tint="pink">Cancellation removes the event from the public catalog and cannot be undone.</InfoCard>
    <LabeledField label="Cancellation reason" placeholder="Explain why the event is being cancelled" value={reason}
      onChangeText={value => { setReason(value); setError(null); }} maxLength={500} multiline editable={!busy} />
    <ErrorNotice message={error} />
    <ActionButton label="Confirm cancellation" kind="coral" busy={busy}
      disabled={!token || !validCancellationReason(reason)} onPress={confirm} />
    <ActionButton label="Keep event" kind="secondary" disabled={busy} onPress={() => { setExpanded(false); setReason(''); setError(null); }} />
  </View>;
}

export function EventOverviewScreen({ id }: { id: number }) {
  const router = useRouter();
  const { state } = useAuth();
  const token = state.kind === 'signedIn' ? state.stored.token : '';
  const [event, setEvent] = useState<OrganizerEvent | null>(null);
  const [summary, setSummary] = useState<ParticipationSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const load = useCallback(async () => {
    if (!token || !Number.isSafeInteger(id) || id <= 0) { setLoading(false); setError('Invalid event ID.'); return; }
    setLoading(true); setError(null);
    try {
      const owned = await getOrganizerEvent(id, token);
      setEvent(owned); setSummary(null);
      if (owned.status === 'published') {
        try { setSummary(await getParticipationSummary(id, token)); }
        catch { setSummary(null); }
      }
    } catch (failure) { setError(organizerError(failure)); }
    finally { setLoading(false); }
  }, [id, token]);
  useFocusEffect(useCallback(() => { void load(); }, [load]));
  const open = (route: typeof links[number]['route']) => {
    const paths = {
      participants: '/organizer-event/participants/[id]',
      reconfirmation: '/organizer-event/reconfirmation/[id]',
      checkin: '/organizer-event/checkin/[id]',
      audience: '/organizer-event/audience/[id]',
    } as const;
    router.push({ pathname: paths[route], params: { id: String(id) } });
  };
  return <OrganizerShell>
    <Header title="Manage event" subtitle={event?.title || 'Your activity'} back />
    {loading ? <Loading /> : error ? <ErrorNotice message={error} retry={() => void load()} /> : event ? <>
      <View style={styles.statusCard}>
        <View style={styles.badge}><Text style={styles.badgeText}>{eventDisplayStatus(event)}</Text></View>
        <Text style={styles.date}>{wibDate(event.starts_at)}</Text>
        <Text style={styles.detail}>{summary ? `${summary.confirmed} of ${event.capacity} spots filled` : `Capacity ${event.capacity}`}</Text>
      </View>
      {event.status === 'draft' ? <>
        <Text style={styles.detail}>Complete the event before publishing to enable participant management.</Text>
        <ActionButton label="Edit draft" onPress={() => router.push({ pathname: '/organizer-event/edit/[id]', params: { id: String(id) } })} />
      </> : <>
        <LargeHeading>Event management</LargeHeading>
        <View style={styles.links}>{links.map(link => <Pressable key={link.route} accessibilityRole="button"
          accessibilityLabel={link.title} onPress={() => open(link.route)} style={({ pressed }) => [styles.link, pressed && styles.pressed]}>
          <View style={styles.linkBody}><Text style={styles.linkTitle}>{link.title}</Text>
            <Text style={styles.detail}>{link.detail}</Text></View>
          <Ionicons name="chevron-forward" color={theme.blue} size={17} />
        </Pressable>)}</View>
        {event.status === 'published' && event.starts_at && new Date(event.starts_at).getTime() > Date.now()
          ? <ActionButton label="Edit event" onPress={() => router.push({ pathname: '/organizer-event/edit-published/[id]', params: { id: String(id) } })} />
          : <Text style={styles.detail}>{event.status === 'cancelled' ? 'Event cancelled' : 'Editing is unavailable after the event starts.'}</Text>}
        {canCancelPublishedEvent(event) ? <EventCancellation key={event.id} event={event} token={token}
          onCancelled={() => { setEvent(current => current?.id === event.id ? { ...current, status: 'cancelled' } : current); setSummary(null); void load(); }} /> : null}
      </>}
    </> : null}
  </OrganizerShell>;
}
const styles = StyleSheet.create({
  statusCard: { borderWidth: 1, borderColor: theme.border, backgroundColor: theme.surface,
    borderRadius: 16, padding: 16, gap: 15 },
  badge: { backgroundColor: theme.paleBlue, borderWidth: 1, borderColor: theme.border,
    borderRadius: 14, paddingHorizontal: 12, paddingVertical: 6, alignSelf: 'flex-start' },
  badgeText: { color: theme.blue, fontFamily: theme.fontBold, fontSize: 11 },
  date: { fontFamily: theme.fontBold, color: theme.ink, fontSize: 16 },
  detail: { fontFamily: theme.fontRegular, color: theme.muted, fontSize: 12, lineHeight: 17 },
  links: { gap: 10 },
  link: { backgroundColor: theme.surface, borderWidth: 1, borderColor: theme.border, borderRadius: 16,
    minHeight: 62, paddingHorizontal: 16, paddingVertical: 12, flexDirection: 'row', alignItems: 'center', gap: 8 },
  linkBody: { flex: 1, gap: 5 },
  linkTitle: { fontFamily: theme.fontBold, color: theme.ink, fontSize: 13 },
  pressed: { opacity: 0.75 },
});

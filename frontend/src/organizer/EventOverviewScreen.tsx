import React, { useCallback, useState } from 'react';
import { useFocusEffect, useRouter } from 'expo-router';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { useAuth } from '../auth/AuthProvider';
import { theme } from '../theme';
import { eventDisplayStatus, getOrganizerEvent, organizerError, getParticipationSummary, wibDate, wibTime, type OrganizerEvent, type ParticipationSummary } from './api';
import { ActionButton, ErrorNotice, Header, InfoCard, Loading, OrganizerShell } from './Components';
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
      setEvent(owned);
      if (owned.status === 'published') {
        try { setSummary(await getParticipationSummary(id, token)); }
        catch { setSummary(null); }
      }
    } catch (failure) { setError(organizerError(failure)); }
    finally { setLoading(false); }
  }, [id, token]);
  useFocusEffect(useCallback(() => { void load(); }, [load]));
  return <OrganizerShell>
    <Header title="Manage event" subtitle={event?.title || 'Your activity'} back/>
    {loading ? <Loading/> : error ? <ErrorNotice message={error} retry={() => void load()}/> : event ? <>
      <InfoCard title={eventDisplayStatus(event)} tint="blue">
        {event.starts_at ? `${wibDate(event.starts_at)} · ${wibTime(event.starts_at)}` : 'Schedule not set yet'}
        {summary ? ` · ${summary.confirmed} of ${event.capacity} spots filled` : ` · Capacity ${event.capacity}`}
      </InfoCard>
      {event.status === 'draft' ? <>
        <InfoCard title="Finish your draft">Add the schedule and registration settings before publishing.</InfoCard>
        <ActionButton label="Edit draft" onPress={() => router.push({ pathname: '/organizer-event/edit/[id]', params: { id: String(event.id) } })}/>
      </> : <>
        <Text style={styles.section}>Event management</Text>
        <InfoCard title="Participants & waitlist">View attendee registrations, waitlist status, and check-in progress.</InfoCard>
        <ActionButton label="Manage participants & check-in" onPress={() => router.push({
          pathname: '/organizer-event/participants/[id]', params: { id: String(event.id) },
        })} />
        <InfoCard title="Attendance reconfirmation" tint="pink">{summary ? `${summary.reconfirmation_unanswered} attendees have not responded yet.` : 'Summary currently unavailable.'}</InfoCard>
        <InfoCard title="Audience insights" tint="yellow">Insights and evidence screens will be added in the next organizer milestone.</InfoCard>
        {event.status === 'published' && event.starts_at && new Date(event.starts_at).getTime() > Date.now()
          ? <ActionButton label="Edit event" onPress={() => router.push({
              pathname: '/organizer-event/edit-published/[id]', params: { id: String(event.id) },
            })} />
          : <ActionButton label={event.status === 'cancelled' ? 'Event cancelled' : 'Event already started'} disabled onPress={() => {}} />}
      </>}
    </> : null}
  </OrganizerShell>;
}
const styles = StyleSheet.create({ section: { color: theme.ink, fontFamily: theme.fontBold, fontSize: 20 } });

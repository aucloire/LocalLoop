import React, { useCallback, useState } from 'react';
import Ionicons from '@expo/vector-icons/Ionicons';
import { useFocusEffect, useLocalSearchParams, useRouter } from 'expo-router';
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from 'react-native';
import { theme } from '../theme';
import { EventPosterImage } from '../ui/EventPosterImage';
import { EmptyState, ErrorState, ParticipantShell } from './Components';
import { eventTime, fetchEvent, formatEventDate, type Event } from './api';
import { useSavedEvents } from './SavedEvents';

export function EventDetailScreen() {
  const router = useRouter();
  const { id } = useLocalSearchParams<{ id: string }>();
  const eventId = Number(id);
  const [event, setEvent] = useState<Event | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const saved = useSavedEvents();
  const load = useCallback(async () => {
    if (!Number.isSafeInteger(eventId) || eventId < 1) { setError('Invalid activity ID.'); setLoading(false); return; }
    setLoading(true); setError(null);
    try { setEvent(await fetchEvent(eventId)); }
    catch { setError('Could not load this activity. It may have been removed.'); }
    finally { setLoading(false); }
  }, [eventId]);
  useFocusEffect(useCallback(() => { void load(); }, [load]));
  const date = formatEventDate(event?.starts_at, { weekday: 'short' });
  const now = Date.now();
  const registrationClosed = !!event?.registration_closes_at && new Date(event.registration_closes_at).getTime() < now;
  const registrationNotOpen = !!event?.registration_opens_at && new Date(event.registration_opens_at).getTime() > now;
  const ended = !!event?.ends_at && new Date(event.ends_at).getTime() < now;
  const canJoin = Boolean(event && !registrationClosed && !registrationNotOpen && !ended);
  return <ParticipantShell>
    <View style={styles.hero}>
      {event?.poster_file ? <EventPosterImage eventId={event.id} file={event.poster_file}
        crop={{ focus_x: 0.5, focus_y: 0.5, zoom: 1 }} fit="contain"/> : <>
        <View style={styles.circleYellow} /><View style={styles.circlePink} /><View style={styles.circleBlue} />
      </>}
      <Pressable style={styles.back} onPress={() => router.back()} accessibilityRole="button" accessibilityLabel="Go back">
        <Ionicons name="chevron-back" size={20} color={theme.blue}/>
      </Pressable>
      <Pressable style={styles.save} accessibilityRole="button" accessibilityLabel={saved.has(eventId) ? 'Unsave activity' : 'Save activity'}
        onPress={() => void saved.toggle(eventId).catch(() => {})}>
        <Ionicons name={saved.has(eventId) ? 'heart' : 'heart-outline'} size={23} color={theme.blue}/>
      </Pressable>
    </View>
    {loading ? <ActivityIndicator color={theme.blue} /> : error ? <ErrorState message={error} retry={() => void load()} /> : event ? <>
      <Text style={styles.title}>{event.title}</Text>
      {event.category ? <View style={styles.category}><Text style={styles.categoryText}>{event.category.toUpperCase()}</Text></View> : null}
      <View style={styles.metadata}>
        <Text style={styles.metaText}><Ionicons name="location-outline" size={15} color={theme.muted}/>  {event.location || (event.event_format === 'online' ? 'Online' : 'Location to be announced')}</Text>
        <Text style={styles.metaText}><Ionicons name="calendar-outline" size={15} color={theme.muted}/>  {date}  ·  {eventTime(event.starts_at)}</Text>
      </View>
      <View style={styles.about}>
        <Text style={styles.sectionHeading}>About this activity</Text>
        <Text style={styles.description}>{event.description || 'Details will be shared by the event organizer.'}</Text>
        {event.registration_closes_at ? <Text style={styles.caption}>Register by {formatEventDate(event.registration_closes_at)}</Text> : null}
      </View>
      <View style={styles.spots}>
        <View style={styles.bubblePink}/><View style={styles.bubbleYellow}/><View style={styles.bubbleBlue}/>
        <Text style={styles.spotText}>Capacity: {event.capacity} spots</Text>
      </View>
      <Pressable accessibilityRole="button" disabled={!canJoin} accessibilityState={{ disabled: !canJoin }}
        style={({ pressed }) => [styles.join, !canJoin && styles.joinDisabled, pressed && canJoin && styles.joinPressed]}
        onPress={() => router.push({ pathname: '/registration/[id]', params: { id: String(event.id) } })}>
        <Text style={[styles.joinText, !canJoin && styles.joinTextDisabled]}>
          {canJoin ? 'Join activity' : registrationClosed ? 'Registration closed' : registrationNotOpen ? 'Registration not open' : 'Activity ended'}
        </Text>
      </Pressable>
    </> : null}
  </ParticipantShell>;
}
const styles = StyleSheet.create({
  hero: { height: 270, borderRadius: 24, backgroundColor: theme.paleBlue, marginHorizontal: -24, marginTop: -20, overflow: 'hidden', position: 'relative' },
  circleYellow: { width: 170, height: 170, borderRadius: 85, position: 'absolute', right: 3, top: 20, backgroundColor: theme.yellow },
  circlePink: { width: 155, height: 155, borderRadius: 78, position: 'absolute', left: 42, top: 120, backgroundColor: theme.palePink },
  circleBlue: { width: 124, height: 124, borderRadius: 62, position: 'absolute', right: 40, top: 154, backgroundColor: theme.blue },
  back: { position: 'absolute', left: 24, top: 36, width: 36, height: 36, borderRadius: 18, backgroundColor: theme.surface, justifyContent: 'center', alignItems: 'center' },
  save: { position: 'absolute', right: 24, top: 36, width: 48, height: 46, borderRadius: 24, backgroundColor: theme.surface, justifyContent: 'center', alignItems: 'center' },
  title: { color: theme.ink, fontFamily: theme.fontBold, fontSize: 27, lineHeight: 35, includeFontPadding: false },
  category: { alignSelf: 'flex-start', backgroundColor: theme.yellow, borderWidth: 1, borderRadius: 16, borderColor: theme.border, height: 29, justifyContent: 'center', paddingHorizontal: 12 },
  categoryText: { fontFamily: theme.fontBold, fontSize: 11, color: theme.blue },
  metadata: { gap: 6 },
  metaText: { color: theme.muted, fontFamily: theme.fontRegular, fontSize: 14, lineHeight: 19 },
  about: { gap: 12 },
  sectionHeading: { color: theme.ink, fontFamily: theme.fontBold, fontSize: 18, lineHeight: 24 },
  description: { color: theme.ink, fontFamily: theme.fontRegular, fontSize: 14, lineHeight: 22 },
  caption: { color: theme.muted, fontFamily: theme.fontRegular, fontSize: 11, lineHeight: 16 },
  spots: { height: 67, borderWidth: 1, borderColor: theme.border, backgroundColor: theme.surface, borderRadius: 18, flexDirection: 'row', alignItems: 'center', paddingHorizontal: 16, gap: 14 },
  bubblePink: { width: 34, height: 34, borderRadius: 17, backgroundColor: theme.palePink },
  bubbleYellow: { width: 34, height: 34, borderRadius: 17, backgroundColor: theme.yellow },
  bubbleBlue: { width: 34, height: 34, borderRadius: 17, backgroundColor: theme.paleBlue },
  join: { height: 50, borderWidth: 1, borderRadius: 25, borderColor: theme.border, backgroundColor: '#F77279', alignItems: 'center', justifyContent: 'center' },
  joinText: { fontFamily: theme.fontBold, color: '#FFFFFF', fontSize: 14 },
  joinDisabled: { backgroundColor: '#C6D3DB', borderColor: '#C6D3DB' },
  joinTextDisabled: { color: theme.muted },
  joinPressed: { opacity: 0.78 },
  spotText: { color: theme.ink, fontFamily: theme.fontBold, fontSize: 12, flexShrink: 1 },
});

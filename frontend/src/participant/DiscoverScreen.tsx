import React, { useCallback, useState } from 'react';
import Ionicons from '@expo/vector-icons/Ionicons';
import { useFocusEffect, useRouter } from 'expo-router';
import { ActivityIndicator, Image, Pressable, StyleSheet, Text, View } from 'react-native';
import { theme } from '../theme';
import { useAuth } from '../auth/AuthProvider';
import { request } from '../api/client';
import { ActivityRow, EmptyState, ErrorState, ParticipantShell, SearchField, SectionTitle } from './Components';
import { fetchEvents, type Event } from './api';

const categories = [
  { label: 'Sports', color: theme.yellow, icon: require('../../assets/figma-icons/sports.png') },
  { label: 'Music', color: theme.palePink, icon: require('../../assets/figma-icons/music.png') },
  { label: 'Outdoors', color: theme.paleBlue, icon: require('../../assets/figma-icons/outdoors.png') },
  { label: 'Social', color: theme.yellow, icon: require('../../assets/figma-icons/social.png') },
] as const;
export function DiscoverScreen() {
  const router = useRouter();
  const { state } = useAuth();
  const token = state.kind === 'signedIn' ? state.stored.token : '';
  const [unread, setUnread] = useState(0);
  const [query, setQuery] = useState('');
  const [events, setEvents] = useState<Event[]>([]);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const load = useCallback(async () => {
    setBusy(true); setError(null);
    try { setEvents((await fetchEvents()).items); }
    catch { setError('Could not load activities. Check your connection.'); }
    finally { setBusy(false); }
  }, []);
  useFocusEffect(useCallback(() => { void load(); }, [load]));
  useFocusEffect(useCallback(() => {
    let live = true;
    if (token) void request<{ unread_count: number }>('/api/notifications/me?limit=1', { token })
      .then(result => { if (live) setUnread(result.unread_count); })
      .catch(() => { if (live) setUnread(0); });
    return () => { live = false; };
  }, [token]));
  function goExplore(category?: string) {
    router.push({ pathname: '/explore', params: { ...(category ? { category } : {}), ...(query ? { q: query } : {}) } });
  }
  return <ParticipantShell tab="Discover">
    <View style={styles.brandRow}>
      <Text style={styles.brand}>localloop.</Text>
      <Pressable accessibilityRole="button" accessibilityLabel={unread > 0 ? `${unread} unread notifications` : 'Notifications'}
        onPress={() => router.push('/participant-notifications')} style={styles.bell}>
        <Ionicons name="notifications-outline" size={21} color={theme.blue} />
        {unread > 0 ? <View style={styles.dot} /> : null}
      </Pressable>
    </View>
    <View style={styles.headline}>
      <Text style={styles.heading}>Find your next thing</Text>
      <Text style={styles.subtitle}>Discover activities happening around you.</Text>
    </View>
    <SearchField placeholder="Search activities or places" value={query} onChangeText={setQuery} onSubmitEditing={() => goExplore()} />
    <View style={styles.categoryGrid}>
      {categories.map(item => <Pressable key={item.label} style={[styles.categoryCard, { backgroundColor: item.color }]}
        accessibilityRole="button" accessibilityLabel={`Explore ${item.label}`}
        onPress={() => goExplore(item.label)}>
        <View style={styles.categoryIcon}><Image source={item.icon} style={{ width: 20, height: 20 }}/></View>
        <Text style={styles.categoryTitle}>{item.label}</Text>
      </Pressable>)}
    </View>
    <View style={styles.banner}>
      <View style={styles.bannerCirclePink}/><View style={styles.bannerCircleYellow}/>
      <Text style={styles.bannerHeading}>Something fun</Text>
      <Text style={styles.bannerHeadingSecond}>is happening nearby!</Text>
      <Text style={styles.bannerCaption}>Find your people and make memories.</Text>
      <Pressable style={styles.bannerButton} accessibilityRole="button" onPress={() => goExplore()}>
        <Text style={styles.bannerButtonText}>Explore now  →</Text>
      </Pressable>
    </View>
    <SectionTitle title="Upcoming nearby" action="See all" onAction={() => goExplore()} />
    {busy ? <ActivityIndicator color={theme.blue} /> : error ? <ErrorState message={error} retry={() => void load()} /> :
      events.length ? events.slice(0, 2).map((event, index) => <ActivityRow key={event.id} event={event} index={index}
        onPress={() => router.push({ pathname: '/event/[id]', params: { id: String(event.id) } })} />)
        : <EmptyState message="No published activities yet. Check back soon." />}
  </ParticipantShell>;
}
const styles = StyleSheet.create({
  bell: { width: 30, height: 30, alignItems: 'center', justifyContent: 'center' },
  dot: { position: 'absolute', width: 10, height: 10, right: 0, top: 0,
    backgroundColor: '#F77279', borderRadius: 5, borderWidth: 1, borderColor: '#FFFFFF' },
  brandRow: { marginTop: 0, height: 30, flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  brand: { fontFamily: theme.fontBold, fontSize: 24, color: theme.blue, includeFontPadding: false },
  headline: { gap: 14 },
  heading: { fontFamily: theme.fontBold, color: theme.ink, fontSize: 26, lineHeight: 32, includeFontPadding: false },
  subtitle: { fontFamily: theme.fontRegular, color: theme.muted, fontSize: 12, lineHeight: 15, includeFontPadding: false },
  categoryGrid: { flexDirection: 'row', justifyContent: 'space-between', gap: 10 },
  categoryCard: { flex: 1, minWidth: 0, maxWidth: 80, height: 86, borderRadius: 16, borderWidth: 1, borderColor: theme.border, alignItems: 'center', paddingTop: 14, justifyContent: 'space-between', paddingBottom: 10 },
  categoryIcon: { width: 28, height: 28, borderRadius: 14, backgroundColor: theme.surface, justifyContent: 'center', alignItems: 'center' },
  categoryTitle: { fontFamily: theme.fontBold, fontSize: 11, color: theme.blue, includeFontPadding: false },
  banner: { height: 155, borderRadius: 22, borderWidth: 1, borderColor: theme.border, backgroundColor: theme.blue, padding: 19, overflow: 'hidden', position: 'relative' },
  bannerCirclePink: { width: 118, height: 118, borderRadius: 59, position: 'absolute', right: -8, top: 0, backgroundColor: theme.palePink },
  bannerCircleYellow: { width: 68, height: 68, borderRadius: 34, position: 'absolute', right: 0, top: 74, backgroundColor: theme.yellow },
  bannerHeading: { fontFamily: theme.fontBold, color: '#FFFFFF', fontSize: 23, lineHeight: 26, includeFontPadding: false },
  bannerHeadingSecond: { fontFamily: theme.fontBold, color: '#FFFFFF', fontSize: 18, lineHeight: 23, includeFontPadding: false },
  bannerCaption: { fontFamily: theme.fontRegular, color: '#FFFFFF', fontSize: 12, marginTop: 17, includeFontPadding: false },
  bannerButton: { backgroundColor: theme.paleBlue, alignSelf: 'flex-start', height: 32, borderRadius: 16, paddingHorizontal: 14, justifyContent: 'center', marginTop: 6 },
  bannerButtonText: { color: theme.blue, fontFamily: theme.fontBold, fontSize: 12, includeFontPadding: false },
});

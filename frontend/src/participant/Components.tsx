import React, { type ReactNode } from 'react';
import Ionicons from '@expo/vector-icons/Ionicons';
import { useRouter } from 'expo-router';
import { Image, Pressable, ScrollView, StyleSheet, Text, TextInput, View, type TextInputProps } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { theme } from '../theme';
import { EventPosterImage } from '../ui/EventPosterImage';
import { BrandHeader } from '../ui/Elements';
import { formatEventDate, eventTime, type Event } from './api';
import { useSavedEvents } from './SavedEvents';

const colors = theme;
const font = { regular: colors.fontRegular, bold: colors.fontBold };
export type TabName = 'Discover' | 'Explore' | 'My Events' | 'Profile';
const tabs = [
  { name: 'Discover', href: '/participant-home', icon: require('../../assets/figma-icons/discover.png') },
  { name: 'Explore', href: '/explore', icon: require('../../assets/figma-icons/explore.png') },
  { name: 'My Events', href: '/my-events', icon: require('../../assets/figma-icons/my-events.png') },
  { name: 'Profile', href: '/participant-profile', icon: require('../../assets/figma-icons/profile.png') },
] as const;

export function ParticipantShell({ tab, children }: { tab?: TabName; children: ReactNode }) {
  const router = useRouter();
  return <SafeAreaView style={styles.safe} edges={['top', 'left', 'right', 'bottom']}>
    <ScrollView style={styles.scroll} contentContainerStyle={styles.content} keyboardShouldPersistTaps="handled">
      {children}
    </ScrollView>
    {tab && <View style={styles.nav} accessibilityRole="tablist">
      {tabs.map(item => {
        const active = tab === item.name;
        return <Pressable accessibilityRole="tab" accessibilityLabel={item.name}
          key={item.name}
          style={({ pressed }) => [styles.navTab, active && styles.navActive, pressed && styles.navPressed]}
          disabled={active} accessibilityState={{ selected: active, disabled: active }}
          onPress={() => router.replace(item.href)}>
          <Image source={item.icon} style={{ width: 20, height: 20, tintColor: active ? colors.blue : colors.muted }} />
          <Text style={[styles.navLabel, active && styles.navSelected]}>{item.name}</Text>
        </Pressable>;
      })}
    </View>}
  </SafeAreaView>;
}

export function ScreenHeaderBack({ title, subtitle }: { title: string; subtitle: string }) {
  const router = useRouter();
  // Figma LocalLoop / Layout / Screen Header · Back (48:557), never Soft Pop Header.
  return <View style={styles.screenHeader}><BrandHeader title={title} subtitle={subtitle} onBack={() => router.back()} /></View>;
}

export function PageHeading({ title, subtitle }: { title: string; subtitle: string }) {
  return <View style={styles.pageTitle}>
    <Text style={styles.pageTitleText}>{title}</Text>
    <Text style={styles.caption}>{subtitle}</Text>
  </View>;
}
export function SearchField(props: TextInputProps) {
  return <View style={styles.search}>
    <Ionicons name="search-outline" size={17} color={colors.muted} />
    <TextInput {...props} style={styles.searchInput} placeholderTextColor={colors.muted}
      accessibilityLabel={props.placeholder || 'Search activities'} returnKeyType="search" />
  </View>;
}
export function Poster({ kind = 'blue', size = 'large', event }: { kind?: 'blue' | 'pink' | 'yellow'; size?: 'large' | 'small'; event?: Event }) {
  return <View style={[styles.poster, size === 'small' ? styles.posterSmall : styles.posterLarge,
    { backgroundColor: kind === 'pink' ? colors.palePink : kind === 'yellow' ? colors.yellow : colors.paleBlue }]}>
    {event?.poster_file ? <EventPosterImage eventId={event.id} file={event.poster_file}
      crop={{ focus_x: event.poster_focus_x ?? 0.5, focus_y: event.poster_focus_y ?? 0.5, zoom: event.poster_zoom ?? 1 }} />
      : <View style={[styles.posterCircle, size === 'small' && styles.posterCircleSmall]} />}
  </View>;
}
export function posterKind(event: Event, index = 0): 'blue' | 'pink' | 'yellow' {
  const name = (event.category || '').toLowerCase();
  if (/social|community|music|workshop|art/.test(name)) return 'pink';
  if (/outdoor|nature|picnic/.test(name)) return 'yellow';
  return index % 3 === 2 ? 'yellow' : 'blue';
}

export function ActivityRow({ event, index = 0, onPress, secondary }: {
  event: Event; index?: number; onPress: () => void; secondary?: string;
}) {
  return <Pressable style={styles.rowCard} onPress={onPress} accessibilityRole="button" accessibilityLabel={`View ${event.title}`}>
    <Poster kind={posterKind(event, index)} size="small" event={event} />
    <View style={styles.rowInfo}>
      <Text style={styles.rowTitle} numberOfLines={2}>{event.title}</Text>
      <Text style={styles.rowMeta} numberOfLines={1}>{secondary || `${formatEventDate(event.starts_at)} · ${event.location || 'Location TBA'}`}</Text>
      <Text style={styles.rowLink}>View activity  ›</Text>
    </View>
  </Pressable>;
}

export function ExploreCard({ event, index = 0, onPress }: { event: Event; index?: number; onPress: () => void }) {
  const saved = useSavedEvents();
  return <Pressable style={styles.exploreCard} onPress={onPress} accessibilityRole="button" accessibilityLabel={`View ${event.title}`}>
    <View>
      <Poster kind={posterKind(event, index)} event={event} />
      <Pressable onPress={eventPress => { eventPress.stopPropagation(); void saved.toggle(event.id).catch(() => {}); }}
        accessibilityRole="button" accessibilityLabel={saved.has(event.id) ? 'Unsave activity' : 'Save activity'}
        style={styles.heart} hitSlop={6}>
        <Ionicons name={saved.has(event.id) ? 'heart' : 'heart-outline'} size={21} color={colors.blue} />
      </Pressable>
    </View>
    <Text style={styles.exploreName} numberOfLines={2}>{event.title}</Text>
    <Text style={styles.exploreMeta} numberOfLines={1}>{formatEventDate(event.starts_at, { weekday: 'short' })} · {event.location || 'TBA'}</Text>
  </Pressable>;
}

export function EmptyState({ message }: { message: string }) {
  return <Text style={styles.empty}>{message}</Text>;
}
export function ErrorState({ message, retry }: { message: string; retry(): void }) {
  return <View style={styles.errorBox}>
    <Text style={styles.errorText}>{message}</Text>
    <Pressable onPress={retry} accessibilityRole="button"><Text style={styles.retry}>Try again</Text></Pressable>
  </View>;
}
export function SectionTitle({ title, action, onAction }: { title: string; action?: string; onAction?: () => void }) {
  return <View style={styles.sectionRow}>
    <Text style={styles.sectionTitle}>{title}</Text>
    {action && onAction ? <Pressable onPress={onAction} accessibilityRole="button"><Text style={styles.sectionAction}>{action}</Text></Pressable> : null}
  </View>;
}
export function EventSummaryRow({ event }: { event: Event }) {
  return <View style={styles.infoRow}>
    <Text style={styles.infoTitle}>{event.title}</Text>
    <Text style={styles.caption}>{formatEventDate(event.starts_at, { weekday: 'short' })} · {eventTime(event.starts_at)}</Text>
  </View>;
}
export function ChoiceRow({ title, subtitle, chosen, onPress }: { title: string; subtitle: string; chosen?: boolean; onPress(): void }) {
  return <Pressable style={styles.infoRow} onPress={onPress} accessibilityRole="checkbox" accessibilityState={{ checked: chosen || false }}>
    <View style={styles.choiceTop}><Text style={styles.infoTitle}>{title}</Text>
      <Ionicons name={chosen ? 'checkbox-outline' : 'square-outline'} size={20} color={colors.blue}/></View>
    <Text style={styles.caption}>{subtitle}</Text>
  </Pressable>;
}

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: colors.cream },
  scroll: { flex: 1 },
  content: { paddingHorizontal: 24, paddingTop: 20, paddingBottom: 30, gap: 15 },
  nav: { minHeight: 74, flexDirection: 'row', justifyContent: 'space-around', paddingVertical: 5, backgroundColor: colors.surface, borderTopWidth: 1, borderColor: colors.border },
  navTab: { flex: 1, maxWidth: 80, alignItems: 'center', justifyContent: 'center', gap: 8, borderRadius: 22 },
  navActive: { backgroundColor: colors.palePink },
  navPressed: { opacity: 0.75 },
  navLabel: { fontFamily: font.regular, color: colors.muted, fontSize: 10, includeFontPadding: false },
  navSelected: { fontFamily: font.bold, color: colors.blue },
  screenHeader: { marginTop: 0, marginBottom: 0 },
  pageTitle: { gap: 15, marginBottom: 0 },
  pageTitleText: { fontFamily: font.bold, fontSize: 29, lineHeight: 36, color: colors.ink, includeFontPadding: false },
  caption: { fontFamily: font.regular, fontSize: 12, lineHeight: 16, color: colors.muted, includeFontPadding: false },
  search: { height: 48, borderWidth: 1, borderColor: colors.border, borderRadius: 24, backgroundColor: colors.surface,
    flexDirection: 'row', alignItems: 'center', paddingHorizontal: 17, gap: 9 },
  searchInput: { flex: 1, height: 44, paddingVertical: 0, fontSize: 13, fontFamily: font.regular, color: colors.ink },
  poster: { overflow: 'hidden', position: 'relative' },
  posterLarge: { height: 95, borderRadius: 13 },
  posterSmall: { width: 86, height: 78, borderRadius: 12 },
  posterCircle: { position: 'absolute', width: 52, height: 52, borderRadius: 26, backgroundColor: colors.yellow, top: 12, right: 20 },
  posterCircleSmall: { width: 55, height: 52, borderRadius: 26, top: 12, right: 15 },
  rowCard: { minHeight: 102, padding: 11, flexDirection: 'row', alignItems: 'center', gap: 15,
    backgroundColor: colors.surface, borderRadius: 17, borderWidth: 1, borderColor: colors.border },
  rowInfo: { flex: 1, gap: 9, justifyContent: 'space-between', alignSelf: 'stretch', paddingTop: 4, paddingBottom: 3 },
  rowTitle: { fontFamily: font.bold, fontSize: 14, lineHeight: 18, color: colors.ink, includeFontPadding: false },
  rowMeta: { fontFamily: font.regular, fontSize: 11, lineHeight: 14, color: colors.muted, includeFontPadding: false },
  rowLink: { fontFamily: font.bold, fontSize: 11, color: colors.blue, includeFontPadding: false },
  exploreCard: { flex: 1, minWidth: 0, backgroundColor: colors.surface, borderRadius: 18, borderWidth: 1, borderColor: colors.border,
    padding: 8, height: 195, gap: 11 },
  heart: { position: 'absolute', right: 4, top: 3, width: 25, height: 25, alignItems: 'center', justifyContent: 'center' },
  exploreName: { fontFamily: font.bold, color: colors.ink, fontSize: 14, lineHeight: 18, includeFontPadding: false },
  exploreMeta: { marginTop: 'auto', marginBottom: 16, fontFamily: font.regular, fontSize: 11, color: colors.muted, includeFontPadding: false },
  empty: { paddingVertical: 20, textAlign: 'center', fontFamily: font.regular, fontSize: 13, color: colors.muted },
  errorBox: { paddingVertical: 12, gap: 10 }, errorText: { color: colors.danger, fontFamily: font.regular, fontSize: 13 },
  retry: { fontFamily: font.bold, fontSize: 13, color: colors.blue, textDecorationLine: 'underline' },
  sectionRow: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', gap: 10, paddingTop: 0 },
  sectionTitle: { fontFamily: font.bold, fontSize: 20, lineHeight: 24, color: colors.ink, includeFontPadding: false },
  sectionAction: { fontFamily: font.bold, fontSize: 12, color: colors.blue, includeFontPadding: false },
  infoRow: { borderWidth: 1, borderColor: colors.border, borderRadius: 17, backgroundColor: colors.surface, paddingHorizontal: 16, paddingVertical: 13, gap: 7, minHeight: 62 },
  infoTitle: { fontFamily: font.bold, fontSize: 13, color: colors.ink, includeFontPadding: false },
  choiceTop: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
});

export const participantStyles = styles;

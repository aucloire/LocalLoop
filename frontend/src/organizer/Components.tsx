import React, { type ReactNode } from 'react';
import Ionicons from '@expo/vector-icons/Ionicons';
import { useRouter } from 'expo-router';
import { ActivityIndicator, Image, Pressable, ScrollView, StyleSheet, Text, TextInput, View, type TextInputProps } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { useAuth } from '../auth/AuthProvider';
import { theme } from '../theme';
import { BrandHeader } from '../ui/Elements';
import { EventPosterImage } from '../ui/EventPosterImage';
import { eventDisplayStatus, wibDate, wibTime, type OrganizerEvent } from './api';

export type OrganizerTab = 'Dashboard' | 'Events' | 'Insights' | 'Profile';
const tabs = [
  { name: 'Dashboard', route: '/organizer-home', icon: require('../../assets/figma-icons/organizer-dashboard.png') },
  { name: 'Events', route: '/organizer-events', icon: require('../../assets/figma-icons/organizer-events.png') },
  { name: 'Insights', route: '/organizer-insights', icon: require('../../assets/figma-icons/organizer-insights.png') },
  { name: 'Profile', route: '/organizer-profile', icon: require('../../assets/figma-icons/organizer-profile.png') },
] as const;
export function OrganizerShell({ children, tab, scroll = true }: { children: ReactNode; tab?: OrganizerTab; scroll?: boolean }) {
  const router = useRouter();
  return <SafeAreaView style={styles.safe} edges={['top', 'bottom', 'left', 'right']}>
    {scroll ? <ScrollView style={styles.scroll} contentContainerStyle={styles.content} keyboardShouldPersistTaps="handled">
      {children}
    </ScrollView> : <View style={[styles.content, { flex: 1 }]}>{children}</View>}
    {tab ? <View style={styles.nav} accessibilityRole="tablist">
      {tabs.map(item => {
        const selected = item.name === tab;
        return <Pressable key={item.name} accessibilityRole="tab" accessibilityState={{ selected, disabled: selected }}
          disabled={selected} onPress={() => router.replace(item.route)} style={({ pressed }) => [styles.navTab, selected && styles.navActive, pressed && styles.pressed]}>
          <Image source={item.icon} style={{ width: 20, height: 20, tintColor: selected ? theme.blue : theme.muted }} />
          <Text style={[styles.navLabel, selected && styles.navSelected]}>{item.name}</Text>
        </Pressable>;
      })}
    </View> : null}
  </SafeAreaView>;
}
export function Header({ title, subtitle, back = false }: { title: string; subtitle: string; back?: boolean }) {
  const router = useRouter();
  return <BrandHeader title={title} subtitle={subtitle} onBack={back ? () => router.back() : undefined} />;
}
export function LargeHeading({ children }: { children: ReactNode }) { return <Text accessibilityRole="header" style={styles.sectionTitle}>{children}</Text>; }
export function InfoCard({ title, children, tint = 'white' }: { title: string; children: ReactNode; tint?: 'blue' | 'yellow' | 'pink' | 'white' }) {
  const backgroundColor = tint === 'blue' ? theme.paleBlue : tint === 'pink' ? theme.palePink : tint === 'yellow' ? theme.yellow : theme.surface;
  return <View style={[styles.infoCard, { backgroundColor }]}>
    <Text style={styles.infoTitle}>{title}</Text><Text style={styles.infoBody}>{children}</Text>
  </View>;
}
export function ActionButton({ label, onPress, disabled = false, busy = false, kind = 'blue' }: {
  label: string; onPress(): void; disabled?: boolean; busy?: boolean; kind?: 'blue' | 'coral' | 'secondary';
}) {
  return <Pressable accessibilityRole="button" accessibilityState={{ disabled: disabled || busy, busy }}
    disabled={disabled || busy} onPress={onPress} style={({ pressed }) => [styles.button, kind === 'coral' && styles.coral, kind === 'secondary' && styles.secondary,
      (disabled || busy) && styles.disabled, pressed && !disabled && !busy && styles.pressed]}>
    {busy ? <ActivityIndicator color={kind === 'secondary' ? theme.blue : '#FFFFFF'} size="small" /> : <Text style={[styles.buttonText, kind === 'secondary' && styles.secondaryText, disabled && styles.disabledText]}>{label}</Text>}
  </Pressable>;
}
export function LabeledField({ label, value, onChangeText, multiline, placeholder, keyboardType, editable = true, maxLength, clearable = false }: {
  label: string; value: string; onChangeText(value: string): void; multiline?: boolean; placeholder: string;
  keyboardType?: TextInputProps['keyboardType']; editable?: boolean; maxLength?: number; clearable?: boolean;
}) {
  const canClear = clearable && editable && value.length > 0;
  const input = <TextInput accessibilityLabel={label} style={[styles.textField, multiline && styles.multiField,
      !editable && styles.textFieldDisabled, clearable && styles.clearableInput]}
      value={value} onChangeText={onChangeText} placeholder={placeholder} placeholderTextColor={theme.muted}
      keyboardType={keyboardType} editable={editable} maxLength={maxLength} multiline={multiline}
      textAlignVertical={multiline ? 'top' : 'center'} selectionColor={theme.blue} />;
  return <View style={styles.formGroup}>
    <Text style={styles.formLabel}>{label}</Text>
    {clearable ? <View style={styles.clearableContainer}>
      {input}
      {canClear ? <Pressable accessibilityRole="button" accessibilityLabel={`Clear ${label}`}
        onPress={() => onChangeText('')} style={({ pressed }) => [styles.clearFieldButton, pressed && styles.pressed]}>
        <Ionicons name="close-circle" size={21} color={theme.muted}/>
      </Pressable> : null}
    </View> : input}
  </View>;
}
export function Loading() { return <ActivityIndicator color={theme.blue} size="large" style={{ marginVertical: 20 }} />; }
export function ErrorNotice({ message, retry }: { message: string | null; retry?: () => void }) {
  if (!message) return null;
  return <View style={styles.errorBox}><Text accessibilityRole="alert" style={styles.errorText}>{message}</Text>
    {retry ? <Pressable onPress={retry} accessibilityRole="button"><Text style={styles.errorRetry}>Try again</Text></Pressable> : null}</View>;
}
export function EmptyMessage({ children }: { children: ReactNode }) { return <Text style={styles.empty}>{children}</Text>; }
export function EventCard({ event, onPress, compact = false }: { event: OrganizerEvent; onPress(): void; compact?: boolean }) {
  const status = eventDisplayStatus(event);
  const { state } = useAuth();
  const posterToken = event.status === 'published' || state.kind !== 'signedIn' ? undefined : state.stored.token;
  return <Pressable accessibilityRole="button" accessibilityLabel={`View ${event.title}`} onPress={onPress}
    style={({ pressed }) => [styles.eventCard, compact && styles.eventCompact, pressed && styles.pressed]}>
    <View style={styles.eventPoster}>{event.poster_file
      ? <EventPosterImage eventId={event.id} file={event.poster_file} token={posterToken}
          crop={{ focus_x: event.poster_focus_x, focus_y: event.poster_focus_y, zoom: event.poster_zoom }}/>
      : <View style={styles.eventCircle}/>}</View>
    <View style={styles.eventText}>
      {compact ? null : <Text style={styles.eventStatus}>{status.toUpperCase()}</Text>}
      <Text style={styles.eventTitle} numberOfLines={2}>{event.title}</Text>
      <Text style={styles.eventMeta} numberOfLines={1}>{status === 'Draft' ? 'Not published yet' : `${wibDate(event.starts_at)} · ${wibTime(event.starts_at)}`}</Text>
      <Text style={styles.eventLink}>{status === 'Draft' ? 'Edit draft' : 'View activity'}  ›</Text>
    </View>
  </Pressable>;
}
export const organizerStyles = StyleSheet.create({
  title: { fontFamily: theme.fontBold, fontSize: 29, lineHeight: 36, color: theme.ink, includeFontPadding: false },
  subtitle: { fontFamily: theme.fontRegular, fontSize: 12, lineHeight: 16, color: theme.muted },
  helper: { fontFamily: theme.fontRegular, fontSize: 12, lineHeight: 18, color: theme.muted },
  bold: { fontFamily: theme.fontBold, color: theme.ink, fontSize: 13 },
  row: { flexDirection: 'row', gap: 14 },
  spacer: { height: 5 },
});
const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: theme.cream }, scroll: { flex: 1 },
  content: { paddingHorizontal: 24, paddingTop: 20, paddingBottom: 38, gap: 15 },
  nav: { minHeight: 74, flexDirection: 'row', justifyContent: 'space-around', paddingVertical: 5, borderTopWidth: 1,
    borderColor: theme.border, backgroundColor: theme.surface },
  navTab: { flex: 1, maxWidth: 80, alignItems: 'center', justifyContent: 'center', gap: 8, borderRadius: 22 },
  navActive: { backgroundColor: theme.palePink },
  navLabel: { fontFamily: theme.fontRegular, color: theme.muted, fontSize: 10, includeFontPadding: false },
  navSelected: { fontFamily: theme.fontBold, color: theme.blue }, pressed: { opacity: 0.75 },
  sectionTitle: { fontFamily: theme.fontBold, color: theme.ink, fontSize: 20, lineHeight: 24, includeFontPadding: false },
  infoCard: { borderWidth: 1, borderColor: theme.border, borderRadius: 17, padding: 16, gap: 10, minHeight: 89 },
  infoTitle: { fontFamily: theme.fontBold, fontSize: 14, color: theme.blue },
  infoBody: { fontFamily: theme.fontRegular, fontSize: 12, color: theme.ink, lineHeight: 17 },
  button: { minHeight: 50, backgroundColor: theme.blue, borderWidth: 1, borderColor: theme.border,
    borderRadius: 25, alignItems: 'center', justifyContent: 'center' },
  coral: { backgroundColor: '#F77279' }, secondary: { backgroundColor: '#FFFFFF' },
  disabled: { backgroundColor: '#C6D3DB', borderColor: '#C6D3DB' },
  buttonText: { color: '#FFFFFF', fontFamily: theme.fontBold, fontSize: 14 },
  secondaryText: { color: theme.blue }, disabledText: { color: theme.muted },
  formGroup: { gap: 9 }, formLabel: { fontFamily: theme.fontBold, fontSize: 13, color: theme.ink },
  textField: { height: 54, borderRadius: 16, borderColor: theme.border, borderWidth: 1, backgroundColor: theme.surface,
    color: theme.ink, fontSize: 13, fontFamily: theme.fontRegular, paddingHorizontal: 15, paddingVertical: 12 },
  textFieldDisabled: { backgroundColor: '#F3F5F6' }, multiField: { height: 100 },
  clearableContainer: { position: 'relative' }, clearableInput: { paddingRight: 53 },
  clearFieldButton: { position: 'absolute', right: 5, top: 5, width: 44, height: 44, alignItems: 'center', justifyContent: 'center' },
  errorBox: { borderRadius: 14, padding: 13, backgroundColor: '#FFF0F0', gap: 9 },
  errorText: { color: theme.danger, fontFamily: theme.fontRegular, fontSize: 13, lineHeight: 18 },
  errorRetry: { color: theme.blue, fontFamily: theme.fontBold, fontSize: 13 },
  empty: { textAlign: 'center', fontFamily: theme.fontRegular, color: theme.muted, paddingVertical: 28, fontSize: 13 },
  eventCard: { minHeight: 114, padding: 16, backgroundColor: theme.surface, borderWidth: 1, borderColor: theme.border,
    borderRadius: 17, flexDirection: 'row', gap: 15 },
  eventCompact: { minHeight: 102, padding: 11 },
  eventPoster: { width: 86, height: 78, borderRadius: 12, backgroundColor: theme.palePink, overflow: 'hidden', justifyContent: 'center', alignItems: 'center' },
  eventCircle: { width: 55, height: 55, borderRadius: 28, backgroundColor: theme.yellow },
  eventText: { flex: 1, gap: 7, justifyContent: 'space-between' },
  eventStatus: { fontFamily: theme.fontBold, fontSize: 10, color: theme.blue },
  eventTitle: { fontFamily: theme.fontBold, fontSize: 16, lineHeight: 19, color: theme.ink, includeFontPadding: false },
  eventMeta: { fontFamily: theme.fontRegular, fontSize: 12, color: theme.muted },
  eventLink: { fontFamily: theme.fontBold, fontSize: 12, color: theme.blue },
});

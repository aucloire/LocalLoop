/** Mobile-first, Expo Go-compatible filters. Keeps the Figma pills but replaces inline menus
 * with accessible bottom sheets. No native date-picker package or SVG transformer needed.
 */
import React, { useEffect, useRef, useState } from 'react';
import Ionicons from '@expo/vector-icons/Ionicons';
import { Animated, Easing, Modal, Pressable, ScrollView, StyleSheet, Text, View, useWindowDimensions } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { theme } from '../theme';
import { calendarDays, canSelectDay, displayDay, jakartaDay, selectableMonthRange, type DateFilter, type QuickDate } from './filterDates';

const quickDates: { id: QuickDate; label: string }[] = [
  { id: 'any', label: 'Any date' },
  { id: 'today', label: 'Today' },
  { id: 'tomorrow', label: 'Tomorrow' },
  { id: 'week', label: 'Next 7 days' },
  { id: 'weekend', label: 'This weekend' },
];

type SheetProps = { visible: boolean; title: string; subtitle: string; onClose(): void; children: React.ReactNode; footer: React.ReactNode };
function FilterSheet({ visible, title, subtitle, onClose, children, footer }: SheetProps) {
  const { height } = useWindowDimensions();
  const insets = useSafeAreaInsets();
  // Keep the native Modal stationary and animate only the sheet.
  // The full-screen dimmer is a fixed background on the modal content rather than
  // a separate animated layer, so it is visible reliably in Expo Go on Android.
  const [mounted, setMounted] = useState(visible);
  const progress = useRef(new Animated.Value(visible ? 1 : 0)).current;
  useEffect(() => {
    if (visible) setMounted(true);
    const animation = Animated.timing(progress, {
      toValue: visible ? 1 : 0,
      duration: visible ? 280 : 200,
      easing: visible ? Easing.out(Easing.cubic) : Easing.in(Easing.cubic),
      useNativeDriver: true,
    });
    animation.start(({ finished }) => {
      // Keep the Modal mounted while the closing animation completes.
      if (finished && !visible) setMounted(false);
    });
    return () => animation.stop();
  }, [visible, progress]);
  const sheetOffset = progress.interpolate({ inputRange: [0, 1], outputRange: [height, 0] });

  return <Modal visible={mounted} animationType="none" transparent statusBarTranslucent onRequestClose={onClose}>
    <View style={sheetStyles.backdrop}>
      <Pressable accessibilityRole="button" accessibilityLabel="Close filter" style={StyleSheet.absoluteFillObject} onPress={onClose} />
      <Animated.View style={[sheetStyles.sheet,
        { maxHeight: Math.round(height * 0.87), paddingBottom: Math.max(insets.bottom, 16),
          transform: [{ translateY: sheetOffset }] }] }>
        <View style={sheetStyles.handle} />
        <View style={sheetStyles.headingRow}>
          <View style={sheetStyles.headingText}>
            <Text style={sheetStyles.title}>{title}</Text>
            <Text style={sheetStyles.subtitle}>{subtitle}</Text>
          </View>
          <Pressable accessibilityLabel="Close filter" accessibilityRole="button" onPress={onClose} style={sheetStyles.close}>
            <Ionicons name="close" size={22} color={theme.blue} />
          </Pressable>
        </View>
        <ScrollView style={sheetStyles.body} contentContainerStyle={sheetStyles.bodyContent} keyboardShouldPersistTaps="handled">
          {children}
        </ScrollView>
        <View style={sheetStyles.footer}>{footer}</View>
      </Animated.View>
    </View>
  </Modal>;
}

function ApplyButton({ label = 'Apply filter', onPress, disabled = false }: { label?: string; onPress(): void; disabled?: boolean }) {
  return <Pressable accessibilityRole="button" disabled={disabled} accessibilityState={{ disabled }}
    style={({ pressed }) => [sheetStyles.apply, disabled && sheetStyles.applyDisabled, pressed && !disabled && sheetStyles.pressed]}
    onPress={onPress}><Text style={[sheetStyles.applyText, disabled && sheetStyles.applyTextDisabled]}>{label}</Text></Pressable>;
}

function OptionRow({ label, selected, onPress }: { label: string; selected: boolean; onPress(): void }) {
  return <Pressable accessibilityRole="radio" accessibilityState={{ checked: selected }}
    onPress={onPress} style={({ pressed }) => [sheetStyles.option, selected && sheetStyles.optionSelected, pressed && sheetStyles.pressed]}>
    <Text style={[sheetStyles.optionText, selected && sheetStyles.optionTextSelected]}>{label}</Text>
    <Ionicons name={selected ? 'checkmark-circle' : 'ellipse-outline'} size={22}
      color={selected ? theme.blue : '#B7C5CD'} />
  </Pressable>;
}

export function LocationFilterSheet({ visible, value, locations, onClose, onApply }: {
  visible: boolean; value: string; locations: string[]; onClose(): void; onApply(location: string): void;
}) {
  const [draft, setDraft] = useState(value);
  useEffect(() => { if (visible) setDraft(value); }, [visible, value]);
  const choices = ['all', ...locations.filter(v => v && v !== 'all')];
  return <FilterSheet visible={visible} title="Choose a location" subtitle="Find activities in a specific place." onClose={onClose}
    footer={<ApplyButton onPress={() => onApply(draft)} />}>
    <View style={sheetStyles.options} accessibilityRole="radiogroup">
      {choices.map(item => <OptionRow key={item} label={item === 'all' ? 'All locations' : item}
        selected={draft === item} onPress={() => setDraft(item)} />)}
    </View>
    {locations.length === 0 && <Text style={sheetStyles.hint}>No published event locations yet.</Text>}
  </FilterSheet>;
}

function monthFor(day: string): { year: number; month: number } {
  const [year, month] = day.split('-').map(Number);
  return { year, month: month - 1 };
}

export function DateFilterSheet({ visible, value, onClose, onApply }: {
  visible: boolean; value: DateFilter; onClose(): void; onApply(date: DateFilter): void;
}) {
  const [mode, setMode] = useState<QuickDate | 'custom'>('any');
  const [start, setStart] = useState<string | null>(null);
  const [end, setEnd] = useState<string | null>(null);
  const [month, setMonth] = useState(() => monthFor(jakartaDay()));
  const [today, setToday] = useState(() => jakartaDay());
  useEffect(() => {
    if (!visible) return;
    const currentDay = jakartaDay();
    setToday(currentDay);
    if (typeof value === 'string') {
      setMode(value); setStart(null); setEnd(null); setMonth(monthFor(currentDay));
    } else {
      // A previously chosen date may be in the past when the sheet opens again.
      // Keep the future portion of a range; never preselect past calendar days.
      const futureEnd = canSelectDay(value.end, currentDay);
      const futureStart = futureEnd ? (canSelectDay(value.start, currentDay) ? value.start : currentDay) : null;
      setMode('custom'); setStart(futureStart); setEnd(futureEnd ? value.end : null);
      setMonth(monthFor(futureStart ?? currentDay));
    }
  }, [visible, value]);
  const moveMonth = (offset: number) => {
    const date = new Date(Date.UTC(month.year, month.month + offset, 1));
    const next = { year: date.getUTCFullYear(), month: date.getUTCMonth() };
    if (!selectableMonthRange(next.year, next.month)) return;
    setMonth(next);
  };
  const chooseWholeMonth = () => {
    const range = selectableMonthRange(month.year, month.month);
    if (!range) return;
    setStart(range.start); setEnd(range.end);
    setToday(jakartaDay());
  };
  const chooseDay = (day: string) => {
    if (!canSelectDay(day)) return;
    setToday(jakartaDay());
    if (!start || end || day < start || !canSelectDay(start)) { setStart(day); setEnd(null); }
    else { setEnd(day); }
  };
  const apply = () => {
    if (mode === 'custom') {
      if (!start || !canSelectDay(start) || (end !== null && !canSelectDay(end))) return;
      onApply({ kind: 'range', start, end: end ?? start });
    } else onApply(mode);
  };
  const days = calendarDays(month.year, month.month);
  const monthTitle = new Intl.DateTimeFormat('en-GB', { timeZone: 'UTC', month: 'long', year: 'numeric' })
    .format(new Date(Date.UTC(month.year, month.month, 1)));
  const hasDate = mode !== 'custom' || (start !== null && canSelectDay(start, today) && (end === null || canSelectDay(end, today)));
  const previousMonth = new Date(Date.UTC(month.year, month.month - 1, 1));
  const previousMonthDisabled = !selectableMonthRange(previousMonth.getUTCFullYear(), previousMonth.getUTCMonth(), today);
  const wholeMonthDisabled = !selectableMonthRange(month.year, month.month, today);
  const currentMonth = month.year === monthFor(today).year && month.month === monthFor(today).month;
  return <FilterSheet visible={visible} title="When do you want to go?" subtitle="Choose a day or a range—even months ahead." onClose={onClose}
    footer={<ApplyButton onPress={apply} disabled={!hasDate} />}>
    <View style={sheetStyles.options} accessibilityRole="radiogroup">
      {quickDates.map(option => <OptionRow key={option.id} label={option.label}
        selected={mode === option.id} onPress={() => setMode(option.id)} />)}
      <OptionRow label="Choose dates" selected={mode === 'custom'} onPress={() => setMode('custom')} />
    </View>
    {mode === 'custom' && <View style={sheetStyles.calendar}>
      <View style={sheetStyles.monthRow}>
        <Pressable accessibilityRole="button" accessibilityLabel="Previous month" disabled={previousMonthDisabled}
          accessibilityState={{ disabled: previousMonthDisabled }} onPress={() => moveMonth(-1)}
          style={[sheetStyles.monthArrow, previousMonthDisabled && sheetStyles.monthArrowDisabled]}>
          <Ionicons name="chevron-back" size={22} color={previousMonthDisabled ? '#AAB8C2' : theme.blue}/>
        </Pressable>
        <Text style={sheetStyles.monthTitle}>{monthTitle}</Text>
        <Pressable accessibilityRole="button" accessibilityLabel="Next month" onPress={() => moveMonth(1)} style={sheetStyles.monthArrow}>
          <Ionicons name="chevron-forward" size={22} color={theme.blue}/>
        </Pressable>
      </View>
      <View style={sheetStyles.weekRow}>{['M','T','W','T','F','S','S'].map((day,i) =>
        <Text key={`${day}-${i}`} style={sheetStyles.weekName}>{day}</Text>)}</View>
      <View style={sheetStyles.days}>
        {days.map((day, i) => {
          if (!day) return <View key={`empty-${i}`} style={sheetStyles.dayCell}/>;
          const disabled = !canSelectDay(day, today);
          const endpoint = !disabled && (day === start || day === end);
          const inside = !disabled && !!start && !!end && day > start && day < end;
          return <View key={day} style={sheetStyles.dayCell}>
            <Pressable accessibilityRole="button" accessibilityLabel={displayDay(day)} disabled={disabled}
              accessibilityState={{ selected: endpoint || inside, disabled }}
              onPress={() => chooseDay(day)} style={({ pressed }) => [sheetStyles.dayButton, inside && sheetStyles.dayInside,
                endpoint && sheetStyles.daySelected, disabled && sheetStyles.dayDisabled,
                pressed && !disabled && sheetStyles.pressed]}>
              <Text style={[sheetStyles.dayText, endpoint && sheetStyles.daySelectedText,
                disabled && sheetStyles.dayDisabledText]}>{Number(day.slice(-2))}</Text>
            </Pressable>
          </View>;
        })}
      </View>
      <Pressable accessibilityRole="button" disabled={wholeMonthDisabled}
        accessibilityState={{ disabled: wholeMonthDisabled }} onPress={chooseWholeMonth}
        style={[sheetStyles.wholeMonth, wholeMonthDisabled && sheetStyles.wholeMonthDisabled]}>
        <Ionicons name="calendar-outline" size={17} color={wholeMonthDisabled ? '#AAB8C2' : theme.blue}/>
        <Text style={[sheetStyles.wholeMonthText, wholeMonthDisabled && sheetStyles.wholeMonthTextDisabled]}>
          {currentMonth ? 'Select remaining days' : 'Select whole month'}
        </Text>
      </Pressable>
      <Text style={sheetStyles.hint}>{start ? `${displayDay(start)}${end ? ` – ${displayDay(end)}` : ' (tap an end date, or apply for this day)'}`
        : 'Tap a start date, then an end date to select a range.'}</Text>
      <Pressable accessibilityRole="button" onPress={() => setMonth(monthFor(jakartaDay()))} style={sheetStyles.todayLink}>
        <Text style={sheetStyles.todayText}>Jump to current month</Text>
      </Pressable>
    </View>}
  </FilterSheet>;
}

const sheetStyles = StyleSheet.create({
  backdrop: { flex: 1, justifyContent: 'flex-end', backgroundColor: 'rgba(17,38,50,0.42)' },
  sheet: { width: '100%', backgroundColor: theme.cream, borderTopLeftRadius: 24, borderTopRightRadius: 24, paddingHorizontal: 24, paddingTop: 10, overflow: 'hidden' },
  handle: { alignSelf: 'center', width: 38, height: 4, borderRadius: 2, backgroundColor: '#B7C5CD', marginBottom: 18 },
  headingRow: { flexDirection: 'row', alignItems: 'flex-start', gap: 12, marginBottom: 14 },
  headingText: { flex: 1, gap: 6 },
  title: { fontFamily: theme.fontBold, fontSize: 21, color: theme.ink },
  subtitle: { fontFamily: theme.fontRegular, fontSize: 12, color: theme.muted, lineHeight: 18 },
  close: { backgroundColor: theme.paleBlue, height: 36, width: 36, borderRadius: 18, alignItems: 'center', justifyContent: 'center' },
  body: { flexGrow: 0, flexShrink: 1 },
  bodyContent: { paddingBottom: 14 },
  footer: { paddingTop: 12, borderTopWidth: StyleSheet.hairlineWidth, borderColor: '#D7E0E6' },
  apply: { height: 50, backgroundColor: theme.blue, borderRadius: 25, justifyContent: 'center', alignItems: 'center', borderWidth: 1, borderColor: theme.border },
  applyDisabled: { backgroundColor: '#C6D3DB', borderColor: '#C6D3DB' },
  applyText: { color: '#FFFFFF', fontFamily: theme.fontBold, fontSize: 14 },
  applyTextDisabled: { color: theme.muted },
  options: { gap: 8 },
  option: { minHeight: 48, backgroundColor: theme.surface, borderRadius: 15, paddingHorizontal: 14, paddingVertical: 10,
    flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', borderWidth: 1, borderColor: '#D7E0E6' },
  optionSelected: { backgroundColor: theme.paleBlue, borderColor: theme.blue },
  optionText: { color: theme.ink, fontFamily: theme.fontRegular, fontSize: 14, flex: 1 },
  optionTextSelected: { fontFamily: theme.fontBold, color: theme.blue },
  pressed: { opacity: 0.76 },
  wholeMonth: { alignSelf: 'stretch', marginTop: 8, minHeight: 42, flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 8, borderRadius: 16, backgroundColor: theme.paleBlue },
  wholeMonthText: { fontFamily: theme.fontBold, color: theme.blue, fontSize: 12 },
  hint: { fontFamily: theme.fontRegular, fontSize: 12, color: theme.muted, lineHeight: 19, marginTop: 10 },
  calendar: { backgroundColor: theme.surface, borderWidth: 1, borderColor: '#D7E0E6', borderRadius: 18, padding: 12, marginTop: 14 },
  monthRow: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', marginBottom: 7 },
  monthArrow: { width: 44, height: 44, alignItems: 'center', justifyContent: 'center', backgroundColor: theme.paleBlue, borderRadius: 22 },
  monthArrowDisabled: { backgroundColor: '#F0F3F5' },
  monthTitle: { color: theme.ink, fontFamily: theme.fontBold, fontSize: 15 },
  weekRow: { flexDirection: 'row', marginBottom: 4 },
  weekName: { width: '14.2857%', textAlign: 'center', color: theme.muted, fontFamily: theme.fontBold, fontSize: 11 },
  days: { flexDirection: 'row', flexWrap: 'wrap' },
  dayCell: { width: '14.2857%', height: 40, alignItems: 'center', justifyContent: 'center' },
  dayButton: { width: 35, height: 35, borderRadius: 18, alignItems: 'center', justifyContent: 'center' },
  dayInside: { backgroundColor: theme.paleBlue },
  daySelected: { backgroundColor: theme.blue },
  dayText: { color: theme.ink, fontFamily: theme.fontRegular, fontSize: 13 },
  daySelectedText: { color: '#FFFFFF', fontFamily: theme.fontBold },
  dayDisabled: { backgroundColor: '#F0F3F5' },
  dayDisabledText: { color: '#AAB8C2' },
  wholeMonthDisabled: { backgroundColor: '#F0F3F5' },
  wholeMonthTextDisabled: { color: '#AAB8C2' },
  todayLink: { alignSelf: 'center', marginTop: 5, minHeight: 40, justifyContent: 'center' },
  todayText: { fontFamily: theme.fontBold, color: theme.blue, fontSize: 12, textDecorationLine: 'underline' },
});

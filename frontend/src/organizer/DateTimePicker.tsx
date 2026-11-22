/** Expo Go-compatible event date and time picker; no native date picker dependency. */
import React, { useEffect, useRef, useState } from 'react';
import Ionicons from '@expo/vector-icons/Ionicons';
import { Animated, Easing, Modal, Pressable, ScrollView, StyleSheet, Text, View, useWindowDimensions } from 'react-native';
import type { ScrollViewInstance } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { theme } from '../theme';
import { calendarDays, canSelectDay, displayDay, jakartaDay, selectableMonthRange } from '../participant/filterDates';
import { ActionButton } from './Components';
import { hourOptions, selectableMinutes } from './timeOptions';

type PickerProps = {
  label: string; value: string; mode: 'date' | 'time'; placeholder: string;
  onChange(value: string): void; minimumDay?: string;
};
function monthOf(day: string) { const [year, m] = day.split('-').map(Number); return { year, month: m - 1 }; }
export function DateTimePicker({ label, value, mode, placeholder, onChange, minimumDay }: PickerProps) {
  const [open, setOpen] = useState(false);
  const [selectedMonth, setSelectedMonth] = useState(() => monthOf(jakartaDay()));
  const [today, setToday] = useState(() => jakartaDay());
  const [selectedHour, setSelectedHour] = useState('09');
  const [selectedMinute, setSelectedMinute] = useState('00');
  const hourScroll = useRef<ScrollViewInstance>(null);
  const minuteScroll = useRef<ScrollViewInstance>(null);
  const { height } = useWindowDimensions();
  const insets = useSafeAreaInsets();
  const [mounted, setMounted] = useState(false);
  const slide = useRef(new Animated.Value(0)).current;
  const min = minimumDay && minimumDay > today ? minimumDay : today;
  useEffect(() => {
    if (open) setMounted(true);
    const animation = Animated.timing(slide, { toValue: open ? 1 : 0,
      duration: open ? 280 : 180, easing: open ? Easing.out(Easing.cubic) : Easing.in(Easing.cubic), useNativeDriver: true });
    animation.start(({ finished }) => { if (finished && !open) setMounted(false); });
    return () => animation.stop();
  }, [open, slide]);
  const start = () => {
    const current = jakartaDay();
    setToday(current);
    setSelectedMonth(monthOf(mode === 'date' && value && value >= current ? value : current));
    if (mode === 'time') {
      const initial = /^([01]\d|2[0-3]):[0-5]\d$/.test(value) ? value : '09:00';
      setSelectedHour(initial.slice(0, 2));
      setSelectedMinute(initial.slice(3, 5));
    }
    setOpen(true);
  };
  const close = () => setOpen(false);
  const pick = (next: string) => { onChange(next); close(); };
  const move = (offset: number) => {
    const d = new Date(Date.UTC(selectedMonth.year, selectedMonth.month + offset, 1));
    if (!selectableMonthRange(d.getUTCFullYear(), d.getUTCMonth(), min)) return;
    setSelectedMonth({ year: d.getUTCFullYear(), month: d.getUTCMonth() });
  };
  const prior = new Date(Date.UTC(selectedMonth.year, selectedMonth.month - 1, 1));
  const priorDisabled = !selectableMonthRange(prior.getUTCFullYear(), prior.getUTCMonth(), min);
  const monthTitle = new Intl.DateTimeFormat('en-GB', { year: 'numeric', month: 'long', timeZone: 'UTC' })
    .format(new Date(Date.UTC(selectedMonth.year, selectedMonth.month, 1)));
  const minutes = selectableMinutes(`${selectedHour}:${selectedMinute}`);
  return <>
    <View style={styles.group}><Text style={styles.label}>{label}</Text>
      <Pressable accessibilityRole="button" accessibilityLabel={`${label}: ${value || placeholder}`} onPress={start}
        style={({ pressed }) => [styles.field, pressed && styles.pressed]}>
        <Text style={[styles.fieldValue, !value && styles.placeholder]}>{mode === 'date' && value ? displayDay(value) : value || placeholder}</Text>
        <Ionicons name={mode === 'date' ? 'calendar-outline' : 'time-outline'} size={20} color={theme.blue} />
      </Pressable></View>
    <Modal visible={mounted} transparent animationType="none" statusBarTranslucent onRequestClose={close}>
      <View style={styles.backdrop}>
        <Pressable style={StyleSheet.absoluteFill} onPress={close} accessibilityRole="button" accessibilityLabel="Close picker" />
        <Animated.View style={[styles.sheet, { maxHeight: height * 0.86, paddingBottom: Math.max(16, insets.bottom),
          transform: [{ translateY: slide.interpolate({ inputRange: [0, 1], outputRange: [height, 0] }) }] }]}>
          <View style={styles.handle}/>
          <View style={styles.top}><Text style={styles.heading}>{label}</Text><Pressable onPress={close} accessibilityRole="button" accessibilityLabel="Close"><Ionicons name="close" size={22} color={theme.blue} /></Pressable></View>
          {mode === 'date' ? <>
            <View style={styles.monthRow}>
              <Pressable disabled={priorDisabled} accessibilityState={{ disabled: priorDisabled }} onPress={() => move(-1)} hitSlop={10}>
                <Ionicons name="chevron-back" size={22} color={priorDisabled ? '#C6D3DB' : theme.blue} /></Pressable>
              <Text style={styles.monthName}>{monthTitle}</Text>
              <Pressable onPress={() => move(1)} hitSlop={10}><Ionicons name="chevron-forward" size={22} color={theme.blue}/></Pressable>
            </View>
            <View style={styles.days}>
              {['M','T','W','T','F','S','S'].map((day, index) => <Text key={`head-${index}`} style={styles.weekDay}>{day}</Text>)}
              {calendarDays(selectedMonth.year, selectedMonth.month).map((day, index) => {
                const enabled = !!day && canSelectDay(day, min);
                return <Pressable key={`day-${index}`} disabled={!enabled} accessibilityRole="button"
                  accessibilityState={{ disabled: !enabled, selected: day === value }} accessibilityLabel={day || 'Empty calendar day'}
                  onPress={() => { if (day) pick(day); }} style={[styles.day, day === value && styles.selected]}>
                  <Text style={[styles.dayText, !enabled && styles.muted, day === value && styles.selectedText]}>{day ? Number(day.slice(-2)) : ''}</Text>
                </Pressable>;
              })}
            </View>
          </> : <View style={styles.timePicker}>
            <Text style={styles.timeHelp}>Times are in WIB (UTC+7). Select an hour and minute.</Text>
            <View style={styles.timeColumns}>
              <View style={styles.timeColumn}>
                <Text style={styles.timeLabel}>Hour</Text>
                <ScrollView ref={hourScroll} style={styles.timeList} nestedScrollEnabled
                  contentContainerStyle={styles.timeListContent} keyboardShouldPersistTaps="always"
                  onContentSizeChange={() => hourScroll.current?.scrollTo({ y: Math.max(0, (Number(selectedHour) - 2) * 48), animated: false })}>
                  {hourOptions.map(hour => <Pressable key={hour} accessibilityRole="button"
                    accessibilityState={{ selected: selectedHour === hour }} onPress={() => setSelectedHour(hour)}
                    style={[styles.timeRow, selectedHour === hour && styles.timeSelected]}>
                    <Text style={styles.timeText}>{hour}</Text>
                  </Pressable>)}
                </ScrollView>
              </View>
              <View style={styles.timeColumn}>
                <Text style={styles.timeLabel}>Minute</Text>
                <ScrollView ref={minuteScroll} style={styles.timeList} nestedScrollEnabled
                  contentContainerStyle={styles.timeListContent} keyboardShouldPersistTaps="always"
                  onContentSizeChange={() => minuteScroll.current?.scrollTo({ y: Math.max(0, (minutes.indexOf(selectedMinute) - 2) * 48), animated: false })}>
                  {minutes.map(minute => <Pressable key={minute} accessibilityRole="button"
                    accessibilityState={{ selected: selectedMinute === minute }} onPress={() => setSelectedMinute(minute)}
                    style={[styles.timeRow, selectedMinute === minute && styles.timeSelected]}>
                    <Text style={styles.timeText}>{minute}</Text>
                  </Pressable>)}
                </ScrollView>
              </View>
            </View>
            <ActionButton label="Confirm time" onPress={() => pick(`${selectedHour}:${selectedMinute}`)} />
          </View>}
        </Animated.View>
      </View>
    </Modal>
  </>;
}
const styles = StyleSheet.create({
  group: { gap: 9 }, label: { fontFamily: theme.fontBold, color: theme.ink, fontSize: 13 },
  field: { minHeight: 54, borderColor: theme.border, borderWidth: 1, borderRadius: 16, backgroundColor: theme.surface,
    paddingHorizontal: 16, flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' },
  fieldValue: { fontFamily: theme.fontRegular, fontSize: 13, color: theme.ink }, placeholder: { color: theme.muted },
  pressed: { opacity: 0.75 },
  backdrop: { flex: 1, backgroundColor: 'rgba(0,0,0,0.42)', justifyContent: 'flex-end' },
  sheet: { backgroundColor: theme.cream, borderTopLeftRadius: 24, borderTopRightRadius: 24, paddingHorizontal: 24, paddingTop: 12, gap: 14 },
  handle: { height: 4, width: 38, borderRadius: 4, backgroundColor: '#B7C5CD', alignSelf: 'center' },
  top: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', paddingVertical: 8 },
  heading: { fontFamily: theme.fontBold, fontSize: 20, color: theme.ink },
  monthRow: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', paddingVertical: 8 },
  monthName: { fontFamily: theme.fontBold, fontSize: 16, color: theme.ink },
  days: { flexDirection: 'row', flexWrap: 'wrap', paddingBottom: 20 },
  weekDay: { width: '14.2857%', textAlign: 'center', paddingVertical: 8, fontFamily: theme.fontBold, color: theme.muted, fontSize: 12 },
  day: { width: '14.2857%', height: 42, alignItems: 'center', justifyContent: 'center', borderRadius: 21 },
  dayText: { fontSize: 13, color: theme.ink, fontFamily: theme.fontRegular }, muted: { color: '#B7C5CD' },
  selected: { backgroundColor: theme.blue }, selectedText: { color: '#FFFFFF', fontFamily: theme.fontBold },
  timePicker: { gap: 14 }, timeHelp: { fontFamily: theme.fontRegular, color: theme.muted, fontSize: 12 },
  timeColumns: { flexDirection: 'row', gap: 12 }, timeColumn: { flex: 1, gap: 8, minWidth: 0 },
  timeLabel: { fontFamily: theme.fontBold, color: theme.ink, fontSize: 13 },
  timeList: { maxHeight: 232 }, timeListContent: { paddingBottom: 8 },
  timeRow: { height: 44, marginBottom: 4, borderWidth: 1, borderColor: theme.border, borderRadius: 14,
    backgroundColor: theme.surface, paddingHorizontal: 16, alignItems: 'center', justifyContent: 'center' },
  timeSelected: { backgroundColor: theme.paleBlue }, timeText: { color: theme.blue, fontFamily: theme.fontBold, fontSize: 14 },
});

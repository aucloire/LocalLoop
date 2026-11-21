import React, { useCallback, useEffect, useState } from 'react';
import Ionicons from '@expo/vector-icons/Ionicons';
import { useFocusEffect, useLocalSearchParams, useRouter } from 'expo-router';
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { theme } from '../theme';
import { EmptyState, ErrorState, ExploreCard, PageHeading, ParticipantShell, SearchField, SectionTitle } from './Components';
import { fetchEvents, type Event, type DateFilter, type LocationFilter, availableCategories } from './api';
import { dateLabel } from './filterDates';
import { DateFilterSheet, LocationFilterSheet } from './FilterSheets';
const categoryColors: Record<string, string> = { Workshop: theme.palePink, Sports: theme.yellow, Community: theme.paleBlue, Music: theme.palePink, Outdoors: theme.paleBlue, Social: theme.yellow };

export function ExploreScreen() {
  const router = useRouter();
  const params = useLocalSearchParams<{ q?: string; category?: string }>();
  const [query, setQuery] = useState(params.q || '');
  const [category, setCategory] = useState(params.category?.trim() || 'All');
  const [catalog, setCatalog] = useState<Event[]>([]);
  const [location, setLocation] = useState<LocationFilter>('all');
  const [date, setDate] = useState<DateFilter>('any');
  const [showLocation, setShowLocation] = useState(false);
  const [showDate, setShowDate] = useState(false);
  const [events, setEvents] = useState<Event[]>([]);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    if (typeof params.q === 'string') setQuery(params.q);
    setCategory(params.category?.trim() || 'All');
  }, [params.q, params.category]);
  const load = useCallback(async () => {
    setBusy(true); setError(null);
    try {
      const [filtered, published] = await Promise.all([
        fetchEvents({ q: query, category, location, date }),
        fetchEvents(),
      ]);
      setEvents(filtered.items); setCatalog(published.items);
    }
    catch { setError('Could not load activities. Check your connection.'); }
    finally { setBusy(false); }
  }, [query, category, location, date]);
  useFocusEffect(useCallback(() => {
    const timer = setTimeout(() => void load(), 350);
    return () => clearTimeout(timer);
  }, [load]));
  const categories = availableCategories(catalog, category);
  const locations = [...new Set(catalog.map(event => event.location?.trim()).filter((value): value is string => !!value))]
    .sort((a, b) => a.localeCompare(b));
  return <><ParticipantShell tab="Explore">
    <PageHeading title="Explore" subtitle="Find a local activity you will love." />
    <SearchField placeholder="Search activities" value={query} onChangeText={setQuery} />
    <ScrollView horizontal showsHorizontalScrollIndicator={false} style={styles.categoryScroller}
      contentContainerStyle={styles.chips} accessibilityLabel="Activity categories">
      {categories.map(item => {
        const selected = category.toLowerCase() === item.toLowerCase();
        return <Pressable key={item} style={({ pressed }) => [styles.chip,
          { backgroundColor: selected ? theme.blue : (categoryColors[item] || theme.surface) },
          pressed && styles.pressed]}
          accessibilityRole="button" accessibilityLabel={`Filter by ${item === 'All' ? 'all activities' : item}`}
          accessibilityState={{ selected }} onPress={() => setCategory(item)}>
          <Text style={[styles.chipText, selected && styles.chipSelectedText]}>{item}</Text>
        </Pressable>;
      })}
    </ScrollView>
    <View style={styles.dropdownRow}>
      <Pressable style={({ pressed }) => [styles.dropdown, pressed && styles.pressed]}
        onPress={() => setShowLocation(true)} accessibilityRole="button" accessibilityLabel={`Location filter: ${location === 'all' ? 'All locations' : location}`}>
        <Ionicons name="location-outline" size={17} color={theme.blue}/>
        <Text numberOfLines={1} style={styles.dropdownText}>{location === 'all' ? 'All locations' : location}</Text>
        <Ionicons name="chevron-down-outline" size={15} color={theme.blue}/>
      </Pressable>
      <Pressable style={({ pressed }) => [styles.dropdown, pressed && styles.pressed]}
        onPress={() => setShowDate(true)} accessibilityRole="button" accessibilityLabel={`Date filter: ${dateLabel(date)}`}>
        <Ionicons name="calendar-outline" size={17} color={theme.blue}/>
        <Text numberOfLines={1} style={styles.dropdownText}>{dateLabel(date)}</Text>
        <Ionicons name="chevron-down-outline" size={15} color={theme.blue}/>
      </Pressable>
    </View>
    <SectionTitle title="Recommended for you" />
    {busy ? <ActivityIndicator color={theme.blue} /> : error ? <ErrorState message={error} retry={() => void load()} /> :
      events.length ? <View style={styles.grid}>{events.map((event, index) =>
        <View style={styles.gridItem} key={event.id}><ExploreCard event={event} index={index}
          onPress={() => router.push({ pathname: '/event/[id]', params: { id: String(event.id) } })}/></View>)}</View> :
        <EmptyState message="No activities match these filters. Try another category or date." />}
  </ParticipantShell>
    <LocationFilterSheet visible={showLocation} value={location} locations={locations}
      onClose={() => setShowLocation(false)} onApply={value => { setLocation(value); setShowLocation(false); }} />
    <DateFilterSheet visible={showDate} value={date}
      onClose={() => setShowDate(false)} onApply={value => { setDate(value); setShowDate(false); }} />
  </>;
}
const styles = StyleSheet.create({
  categoryScroller: { flexGrow: 0, marginHorizontal: -24 },
  chips: { paddingHorizontal: 24, flexDirection: 'row', gap: 11, alignItems: 'center' },
  chip: { borderWidth: 1, borderColor: theme.border, height: 36, minWidth: 61, borderRadius: 18, paddingHorizontal: 14, alignItems: 'center', justifyContent: 'center' },
  chipText: { fontSize: 11, fontFamily: theme.fontBold, color: theme.blue, includeFontPadding: false },
  chipSelectedText: { color: '#FFFFFF' },
  pressed: { opacity: 0.75 },
  dropdownRow: { flexDirection: 'row', gap: 15 },
  dropdown: { flex: 1, minWidth: 0, height: 34, borderRadius: 17, borderWidth: 1, borderColor: theme.border, backgroundColor: theme.surface,
    flexDirection: 'row', paddingHorizontal: 10, justifyContent: 'space-between', alignItems: 'center', gap: 7 },
  dropdownText: { color: theme.blue, fontFamily: theme.fontBold, fontSize: 12, includeFontPadding: false, flex: 1 },
  grid: { flexDirection: 'row', flexWrap: 'wrap', marginHorizontal: -5, rowGap: 10 },
  gridItem: { width: '50%', paddingHorizontal: 5 },
});

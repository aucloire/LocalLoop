import React, { useEffect, useState } from 'react';
import Ionicons from '@expo/vector-icons/Ionicons';
import { Modal, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { theme } from '../theme';
import { FormField } from '../ui/Elements';
import { eventCategories, isEventCategory } from './categories';

type Props = { value: string; onChange(value: string): void };

export function CategoryPicker({ value, onChange }: Props) {
  const [open, setOpen] = useState(false);
  const [custom, setCustom] = useState(false);
  const insets = useSafeAreaInsets();

  useEffect(() => {
    if (value && !isEventCategory(value)) setCustom(true);
  }, [value]);

  const choose = (category: string) => {
    setCustom(false);
    onChange(category);
    setOpen(false);
  };
  const chooseCustom = () => {
    setCustom(true);
    onChange('');
    setOpen(false);
  };

  return <>
    <View style={styles.group}>
      <Pressable accessibilityRole="button" accessibilityLabel={`Category: ${value || 'Select category'}`}
        onPress={() => setOpen(true)} style={({ pressed }) => [styles.field, pressed && styles.pressed]}>
        <Text style={styles.fieldLabel}>Category</Text>
        <View style={styles.fieldRow}>
          <Text style={[styles.fieldValue, !value && styles.placeholder]} numberOfLines={1}>
            {value || (custom ? 'Custom category' : 'Choose a category (optional)')}
          </Text>
          <Ionicons name="chevron-down" size={19} color={theme.blue}/>
        </View>
      </Pressable>
      {custom ? <FormField label="Custom category" placeholder="Enter a category" value={value}
        onChangeText={onChange} maxLength={64} /> : null}
    </View>
    <Modal visible={open} transparent animationType="slide" onRequestClose={() => setOpen(false)}>
      <View style={styles.backdrop}>
        <Pressable style={StyleSheet.absoluteFill} onPress={() => setOpen(false)}
          accessibilityRole="button" accessibilityLabel="Close categories" />
        <View style={[styles.sheet, { paddingBottom: Math.max(16, insets.bottom) }]}>
          <View style={styles.handle}/>
          <View style={styles.headingRow}>
            <Text style={styles.heading}>Event category</Text>
            <Pressable accessibilityRole="button" accessibilityLabel="Close" onPress={() => setOpen(false)}>
              <Ionicons name="close" size={22} color={theme.blue}/>
            </Pressable>
          </View>
          <ScrollView style={styles.list} contentContainerStyle={styles.listContent} keyboardShouldPersistTaps="always">
            <Pressable onPress={() => choose('')} accessibilityRole="button"
              accessibilityState={{ selected: !value && !custom }} style={styles.option}>
              <Text style={styles.optionText}>No category</Text>
              {!value && !custom ? <Ionicons name="checkmark" size={18} color={theme.blue}/> : null}
            </Pressable>
            {eventCategories.map(category => <Pressable key={category} onPress={() => choose(category)}
              accessibilityRole="button" accessibilityState={{ selected: value === category }}
              style={[styles.option, value === category && styles.selected]}>
              <Text style={styles.optionText}>{category}</Text>
              {value === category ? <Ionicons name="checkmark" size={18} color={theme.blue}/> : null}
            </Pressable>)}
            <Pressable onPress={chooseCustom} accessibilityRole="button"
              accessibilityState={{ selected: custom }} style={[styles.option, custom && styles.selected]}>
              <Text style={styles.optionText}>Other / custom category</Text>
              {custom ? <Ionicons name="checkmark" size={18} color={theme.blue}/> : null}
            </Pressable>
          </ScrollView>
        </View>
      </View>
    </Modal>
  </>;
}

const styles = StyleSheet.create({
  group: { gap: 10 },
  field: { minHeight: 66, backgroundColor: theme.surface, borderRadius: theme.fieldRadius,
    borderWidth: 1, borderColor: theme.border, paddingHorizontal: theme.fieldHorizontalPadding,
    paddingTop: theme.fieldVerticalPadding, paddingBottom: 10, gap: 7 },
  fieldLabel: { fontSize: 13, fontFamily: theme.fontRegular, color: theme.muted },
  fieldRow: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', flex: 1, gap: 8 },
  fieldValue: { flex: 1, fontSize: 14, fontFamily: theme.fontRegular, color: theme.ink },
  placeholder: { color: theme.muted },
  pressed: { opacity: 0.75 },
  backdrop: { flex: 1, backgroundColor: 'rgba(0,0,0,0.42)', justifyContent: 'flex-end' },
  sheet: { backgroundColor: theme.cream, borderTopLeftRadius: 24, borderTopRightRadius: 24,
    paddingHorizontal: 24, paddingTop: 12, maxHeight: '80%', gap: 14 },
  handle: { height: 4, width: 38, borderRadius: 4, backgroundColor: '#B7C5CD', alignSelf: 'center' },
  headingRow: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', paddingVertical: 8 },
  heading: { fontFamily: theme.fontBold, fontSize: 20, color: theme.ink },
  list: { flexGrow: 0 }, listContent: { gap: 8, paddingBottom: 10 },
  option: { minHeight: 48, backgroundColor: theme.surface, borderRadius: 14,
    borderWidth: 1, borderColor: theme.border, flexDirection: 'row', alignItems: 'center',
    justifyContent: 'space-between', paddingHorizontal: 16 },
  selected: { backgroundColor: theme.paleBlue },
  optionText: { fontFamily: theme.fontRegular, fontSize: 14, color: theme.ink },
});

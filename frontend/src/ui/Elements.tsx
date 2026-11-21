import React, { useState } from 'react';
import Ionicons from '@expo/vector-icons/Ionicons';
import { ActivityIndicator, Pressable, StyleSheet, Text, TextInput, View, type TextInputProps } from 'react-native';
import { theme } from '../theme';

export function BrandHeader({ title, subtitle, onBack }: {
  title: string; subtitle: string; onBack?: () => void;
}) {
  return <View style={[styles.header, onBack ? styles.headerWithBack : styles.headerWithoutBack]}>
    <View style={[styles.brandRow, onBack ? styles.brandRowWithBack : styles.brandRowWithoutBack]}>
      {onBack ? <Pressable accessibilityRole="button" accessibilityLabel="Go back" onPress={onBack}
        hitSlop={6} style={styles.back}><Text style={styles.backText}>‹</Text></Pressable> : null}
      <Text style={[styles.brand, onBack && styles.brandWithBack]}>localloop.</Text>
    </View>
    <Text style={[styles.heading, onBack && styles.headingWithBack]}>{title}</Text>
    <Text style={styles.subtitle}>{subtitle}</Text>
  </View>;
}

export function FormField({ label, error, secureTextEntry, ...props }: TextInputProps & { label: string; error?: boolean }) {
  const [visible, setVisible] = useState(false);
  const password = secureTextEntry === true;
  return <View style={[styles.field, error && styles.fieldError]}>
    <Text style={styles.label}>{label}</Text>
    <View style={styles.inputRow}>
      <TextInput style={[styles.input, password && !visible && styles.maskedInput]} placeholderTextColor={theme.muted} selectionColor={theme.blue}
        accessibilityLabel={label} secureTextEntry={password && !visible}
        {...props} />
      {password ? <Pressable accessibilityRole="button" accessibilityLabel={visible ? 'Hide password' : 'Show password'}
        accessibilityState={{ expanded: visible }} hitSlop={8}
        onPress={() => setVisible(current => !current)} style={styles.visibilityButton}>
        <Ionicons name={visible ? 'eye-off-outline' : 'eye-outline'} size={19} color={theme.muted} />
      </Pressable> : null}
    </View>
  </View>;
}

export function PrimaryButton({ label, onPress, busy = false, disabled = false }: {
  label: string; onPress(): void; busy?: boolean; disabled?: boolean;
}) {
  return <Pressable onPress={onPress} disabled={busy || disabled} accessibilityRole="button"
    accessibilityState={{ disabled: busy || disabled, busy }}
    style={({ pressed }) => [styles.button, disabled && styles.buttonDisabled, busy && styles.buttonBusy, pressed && !busy && !disabled && styles.buttonPressed]}>
    {busy ? <ActivityIndicator color="#FFFFFF" /> : <Text style={[styles.buttonLabel, disabled && styles.buttonLabelDisabled]}>{label}</Text>}
  </Pressable>;
}

export function ErrorMessage({ message }: { message: string | null }) {
  return message ? <Text accessibilityRole="alert" style={styles.error}>{message}</Text> : null;
}

export function TextLink({ question, action, onPress }: { question: string; action: string; onPress(): void }) {
  return <Pressable onPress={onPress} accessibilityRole="link" style={styles.link}>
    <Text style={styles.linkText}>{question} <Text style={styles.linkAction}>{action}</Text></Text>
  </Pressable>;
}

export function ScreenLoading({ message = 'Loading LocalLoop…' }: { message?: string }) {
  return <View style={styles.loading}>
    <ActivityIndicator color={theme.blue} size="large" />
    <Text style={styles.subtitle}>{message}</Text>
  </View>;
}

const styles = StyleSheet.create({
  header: { marginBottom: 5 },
  headerWithoutBack: { gap: 0 },
  headerWithBack: { gap: 0 },
  brandRow: { flexDirection: 'row', alignItems: 'center' },
  brandRowWithoutBack: { height: 18, marginBottom: 16 },
  brandRowWithBack: { height: 36, marginBottom: 4, gap: theme.brandBackGap },
  brand: { fontSize: 15, fontFamily: theme.fontBold, color: theme.blue, includeFontPadding: false },
  brandWithBack: { fontSize: 14, lineHeight: 17 },
  back: { width: 36, height: 36, borderRadius: 18, backgroundColor: theme.paleBlue, alignItems: 'center', justifyContent: 'center' },
  backText: { fontSize: 25, lineHeight: 27, fontFamily: theme.fontBold, color: theme.blue, includeFontPadding: false, textAlign: 'center', marginTop: -3 },
  heading: { fontSize: 27, lineHeight: 33, fontFamily: theme.fontBold, includeFontPadding: false, color: theme.ink, marginBottom: 16 },
  headingWithBack: { fontSize: 25, lineHeight: 30, marginBottom: 13 },
  subtitle: { fontSize: 12, lineHeight: 15, fontFamily: theme.fontRegular, includeFontPadding: false, color: theme.muted },
  field: { height: 66, backgroundColor: theme.surface, borderRadius: theme.fieldRadius, borderWidth: 1, borderColor: theme.border,
    paddingHorizontal: theme.fieldHorizontalPadding, paddingTop: theme.fieldVerticalPadding, paddingBottom: 10, gap: theme.fieldGap },
  fieldError: { borderColor: theme.danger },
  label: { fontSize: 13, lineHeight: 16, includeFontPadding: false, fontFamily: theme.fontRegular, color: theme.muted },
  inputRow: { flex: 1, flexDirection: 'row', alignItems: 'center', minHeight: 18 },
  input: { flex: 1, padding: 0, margin: 0, fontSize: 14, lineHeight: 18, includeFontPadding: false,
    fontFamily: theme.fontRegular, color: theme.ink, minHeight: 18 },
  maskedInput: { letterSpacing: -0.4 },
  visibilityButton: { width: 28, height: 26, alignItems: 'center', justifyContent: 'center', marginRight: -5 },
  button: { height: theme.primaryButtonHeight, borderRadius: theme.primaryButtonRadius, backgroundColor: theme.blue,
    borderWidth: 1, borderColor: theme.border, alignItems: 'center', justifyContent: 'center' },
  buttonPressed: { opacity: 0.78 },
  buttonBusy: { opacity: 0.82 },
  buttonDisabled: { backgroundColor: '#C6D3DB', borderColor: '#C6D3DB' }, // Figma Button / Primary / Disabled
  buttonLabelDisabled: { color: theme.muted },
  buttonLabel: { fontSize: 14, fontFamily: theme.fontBold, color: '#FFFFFF', includeFontPadding: false },
  error: { fontSize: 13, lineHeight: 20, fontFamily: theme.fontRegular, color: theme.danger },
  link: { height: 16, alignItems: 'center', justifyContent: 'center' },
  linkText: { fontSize: 13, lineHeight: 16, fontFamily: theme.fontRegular, color: theme.muted, includeFontPadding: false },
  linkAction: { textDecorationLine: 'underline' },
  loading: { flex: 1, alignItems: 'center', justifyContent: 'center', gap: 12, backgroundColor: theme.cream },
});

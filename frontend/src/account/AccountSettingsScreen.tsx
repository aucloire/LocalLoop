import React, { useEffect, useState } from 'react';
import { useRouter } from 'expo-router';
import { ScrollView, StyleSheet, Text, TextInput, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { useAuth } from '../auth/AuthProvider';
import { userFacingError } from '../api/client';
import { theme } from '../theme';
import { BrandHeader, PrimaryButton } from '../ui/Elements';

export function AccountSettingsScreen() {
  const router = useRouter();
  const { state, updateFullName } = useAuth();
  const profile = state.kind === 'signedIn' ? state.profile : null;
  const [name, setName] = useState(profile?.full_name || '');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => { setName(profile?.full_name || ''); }, [profile?.full_name]);
  async function save() {
    const trimmed = name.trim();
    if (!trimmed) { setError('Full name must not be empty.'); return; }
    if (trimmed.length > 120) { setError('Full name is too long.'); return; }
    setBusy(true); setError(null);
    try { await updateFullName(trimmed); router.back(); }
    catch (failure) { setError(userFacingError(failure)); }
    finally { setBusy(false); }
  }
  return <SafeAreaView style={styles.safe} edges={['top', 'bottom', 'left', 'right']}>
    <ScrollView contentContainerStyle={styles.content} keyboardShouldPersistTaps="handled">
    <BrandHeader title="Account settings" subtitle="Update the information linked to your profile." onBack={() => router.back()} />
    <View style={styles.fields}>
      <View style={styles.field}><Text style={styles.label}>Full name</Text>
        <TextInput accessibilityLabel="Full name" value={name} onChangeText={setName} maxLength={120}
          placeholder="Your full name" placeholderTextColor={theme.muted} style={styles.input} /></View>
      <View style={styles.field}><Text style={styles.label}>Email</Text>
        <View style={styles.readOnly}><Text style={styles.readOnlyText}>{profile?.email || ''}</Text></View></View>
    </View>
    <View style={styles.privacy}><Text style={styles.privacyHeading}>Privacy</Text>
      <Text style={styles.note}>Only your full name can currently be changed. Email, phone, and preferred location editing are not yet supported by the API.</Text>
    </View>
    {error ? <Text accessibilityRole="alert" style={styles.error}>{error}</Text> : null}
    </ScrollView>
    <View style={styles.footer}><PrimaryButton label="Save changes" onPress={() => void save()} busy={busy} disabled={!name.trim()} /></View>
  </SafeAreaView>;
}
const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: theme.cream },
  content: { paddingHorizontal: 24, paddingTop: 20, paddingBottom: 24, gap: 15 },
  footer: { paddingHorizontal: 24, paddingBottom: 18, paddingTop: 10, backgroundColor: theme.cream },
  fields: { gap: 10, marginTop: 20 },
  field: { gap: 9 },
  label: { color: theme.ink, fontFamily: theme.fontBold, fontSize: 13 },
  input: { height: 54, borderRadius: 16, borderWidth: 1, borderColor: theme.border, paddingHorizontal: 16,
    backgroundColor: theme.surface, color: theme.ink, fontFamily: theme.fontRegular, fontSize: 13 },
  readOnly: { height: 54, borderRadius: 16, borderWidth: 1, borderColor: theme.border, paddingHorizontal: 16,
    backgroundColor: '#F3F5F6', justifyContent: 'center' },
  readOnlyText: { color: theme.muted, fontFamily: theme.fontRegular, fontSize: 13 },
  privacy: { backgroundColor: theme.paleBlue, borderRadius: 16, borderWidth: 1, borderColor: theme.border,
    padding: 16, gap: 9, marginTop: 5 },
  privacyHeading: { color: theme.blue, fontFamily: theme.fontBold, fontSize: 14 },
  note: { color: theme.ink, fontFamily: theme.fontRegular, fontSize: 12, lineHeight: 17 },
  error: { color: theme.danger, fontFamily: theme.fontRegular, fontSize: 12 },
});

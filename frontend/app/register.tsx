import React, { useState } from 'react';
import { useRouter } from 'expo-router';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { AuthScreen } from '../src/ui/AuthScreen';
import { BrandHeader, ErrorMessage, FormField, PrimaryButton, TextLink } from '../src/ui/Elements';
import { registrationError, type Role } from '../src/lib/contracts';
import { userFacingError } from '../src/api/client';
import { AccountCreatedButLoginFailed, useAuth } from '../src/auth/AuthProvider';
import { theme } from '../src/theme';

export default function RegisterScreen() {
  const router = useRouter();
  const { signUp } = useAuth();
  const [role, setRole] = useState<Role>('participant');
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  async function submit() {
    if (busy) return;
    const validation = registrationError(fullName, email, password);
    if (validation) { setError(validation); return; }
    setBusy(true);
    setError(null);
    try { await signUp(fullName, email, password, role); }
    catch (failure) {
      if (failure instanceof AccountCreatedButLoginFailed) {
        setError(failure.message);
      } else {
        setError(userFacingError(failure));
      }
    }
    finally { setBusy(false); }
  }
  return <AuthScreen>
    <BrandHeader title="Create account" subtitle="Join the LocalLoop community." onBack={() => router.back()} />
    <View style={styles.roleBox}>
      <Text style={styles.roleLabel}>ACCOUNT TYPE</Text>
      <View style={styles.segment} accessibilityRole="radiogroup">
        {(['participant', 'organizer'] as const).map(option =>
          <Pressable key={option} onPress={() => setRole(option)} accessibilityRole="radio"
            accessibilityState={{ checked: role === option }}
            style={[styles.option, role === option && styles.selected]}>
            <Text style={[styles.optionText, role === option && styles.selectedText]}>
              {option === 'participant' ? 'Participant' : 'Organizer'}
            </Text>
          </Pressable>)}
      </View>
    </View>
    <FormField label="Full name" placeholder="Your name" value={fullName}
      onChangeText={setFullName} textContentType="name" autoComplete="name" maxLength={120} />
    <FormField label="Email" placeholder="name@example.com" value={email}
      onChangeText={setEmail} keyboardType="email-address" autoCapitalize="none" autoCorrect={false}
      textContentType="emailAddress" autoComplete="email" />
    <FormField label="Password" placeholder="At least 12 characters" value={password}
      onChangeText={setPassword} secureTextEntry textContentType="newPassword" autoComplete="new-password"
      returnKeyType="done" onSubmitEditing={() => void submit()} />
    <ErrorMessage message={error} />
    <PrimaryButton label="Create account" onPress={() => void submit()} busy={busy} />
    <TextLink question="Already have an account?" action="Log in" onPress={() => router.replace('/login')} />
  </AuthScreen>;
}
const styles = StyleSheet.create({
  roleBox: { height: 79, gap: 9 },
  roleLabel: { fontSize: 12, fontFamily: theme.fontBold, color: theme.ink },
  segment: { flex: 1, flexDirection: 'row', borderRadius: theme.accountSelectorRadius, backgroundColor: theme.surface, borderWidth: 1, borderColor: theme.border, padding: theme.accountSelectorPadding, gap: 4 },
  option: { flex: 1, justifyContent: 'center', alignItems: 'center', borderRadius: theme.accountSelectedRadius },
  selected: { backgroundColor: theme.palePink },
  optionText: { fontFamily: theme.fontRegular, fontSize: 14, color: theme.muted },
  selectedText: { fontFamily: theme.fontBold, color: theme.blue },
});

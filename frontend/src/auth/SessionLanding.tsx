import React, { useState } from 'react';
import { useRouter } from 'expo-router';
import { AuthScreen } from '../ui/AuthScreen';
import { BrandHeader, ErrorMessage, FormField, PrimaryButton, ScreenLoading, TextLink } from '../ui/Elements';
import { signInError } from '../lib/contracts';
import { userFacingError } from '../api/client';
import { useAuth } from './AuthProvider';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { theme } from '../theme';
import { DiscoverScreen } from '../participant/DiscoverScreen';
import { DashboardScreen } from '../organizer/DashboardScreen';

export function LoginScreen() {
  const router = useRouter();
  const { signIn } = useAuth();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  async function submit() {
    if (busy) return;
    const validation = signInError(email, password);
    if (validation) { setError(validation); return; }
    setBusy(true);
    setError(null);
    try { await signIn(email, password); }
    catch (failure) { setError(userFacingError(failure)); }
    finally { setBusy(false); }
  }
  return <AuthScreen>
    <BrandHeader title="Welcome back" subtitle="Discover local moments. Make every seat count." />
    <FormField label="Email" placeholder="you@example.com" value={email}
      onChangeText={setEmail} autoCapitalize="none" autoCorrect={false}
      keyboardType="email-address" textContentType="emailAddress" autoComplete="email" returnKeyType="next" />
    <FormField label="Password" placeholder="Enter your password" value={password}
      onChangeText={setPassword} secureTextEntry textContentType="password" autoComplete="password"
      returnKeyType="done" onSubmitEditing={() => void submit()} />
    <ErrorMessage message={error} />
    <PrimaryButton label="Log in" onPress={() => void submit()} busy={busy} />
    <TextLink question="New here?" action="Create an account" onPress={() => router.push('/register')} />
  </AuthScreen>;
}

/** Stable entry screen for every authentication state. */
export default function SessionLanding() {
  const { state, retry, signOut } = useAuth();
  // Auth changes update this mounted screen directly; no redirect is required.
  if (state.kind === 'loading') return <ScreenLoading />;
  if (state.kind === 'signedOut') return <LoginScreen />;
  if (state.kind === 'signedIn') return state.profile.role === 'organizer' ? <DashboardScreen /> : <DiscoverScreen />;
  return <View style={styles.container}>
    <Text style={styles.heading}>Connection unavailable</Text>
    <Text style={styles.body}>{state.message}</Text>
    <PrimaryButton label="Try again" onPress={() => void retry()} />
    <Pressable onPress={() => void signOut()} accessibilityRole="button" style={styles.signOut}>
      <Text style={styles.signOutText}>Sign out instead</Text>
    </Pressable>
  </View>;
}
const styles = StyleSheet.create({
  container: { flex: 1, justifyContent: 'center', padding: 24, gap: 20, backgroundColor: theme.cream },
  heading: { fontSize: 25, fontWeight: '700', color: theme.ink },
  body: { fontSize: 14, lineHeight: 22, color: theme.muted },
  signOut: { alignSelf: 'center', padding: 12 },
  signOutText: { color: theme.blue, fontWeight: '700' },
});

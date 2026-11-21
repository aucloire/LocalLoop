import React, { useState } from 'react';
import { useRouter } from 'expo-router';
import { AuthScreen } from '../src/ui/AuthScreen';
import { BrandHeader, ErrorMessage, FormField, PrimaryButton, TextLink } from '../src/ui/Elements';
import { signInError } from '../src/lib/contracts';
import { userFacingError } from '../src/api/client';
import { useAuth } from '../src/auth/AuthProvider';

export default function LoginScreen() {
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

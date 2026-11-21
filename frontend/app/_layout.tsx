import React from 'react';
import { Stack } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import { useFonts, Inter_400Regular, Inter_700Bold } from '@expo-google-fonts/inter';
import { AuthProvider, useAuth } from '../src/auth/AuthProvider';
import { ScreenLoading } from '../src/ui/Elements';
import { theme } from '../src/theme';

function GuardedStack() {
  const { state } = useAuth();
  const [fontsLoaded, fontError] = useFonts({ Inter_400Regular, Inter_700Bold });
  if (!fontsLoaded && !fontError) return <ScreenLoading />;
  if (fontError) throw fontError;
  if (state.kind === 'loading') return <ScreenLoading />;
  return <>
    <StatusBar style="dark" />
    <Stack screenOptions={{ headerShown: false, contentStyle: { backgroundColor: theme.cream } }}>
      <Stack.Screen name="index" />
      <Stack.Protected guard={state.kind === 'signedOut'}>
        <Stack.Screen name="login" />
        <Stack.Screen name="register" />
      </Stack.Protected>
      <Stack.Protected guard={state.kind === 'signedIn' && state.profile.role === 'participant'}>
        <Stack.Screen name="participant-home" />
      </Stack.Protected>
      <Stack.Protected guard={state.kind === 'signedIn' && state.profile.role === 'organizer'}>
        <Stack.Screen name="organizer-home" />
      </Stack.Protected>
    </Stack>
  </>;
}

export default function RootLayout() {
  return <AuthProvider><GuardedStack /></AuthProvider>;
}

import React, { useCallback, useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { Stack } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import { useFonts, Inter_400Regular, Inter_500Medium, Inter_700Bold } from '@expo-google-fonts/inter';
import * as SplashScreen from 'expo-splash-screen';
import { AuthProvider, useAuth } from '../src/auth/AuthProvider';
import { ScreenLoading } from '../src/ui/Elements';
import { LaunchScreen } from '../src/ui/LaunchScreen';
import { theme } from '../src/theme';
import { SavedEventsProvider } from '../src/participant/SavedEvents';

void SplashScreen.preventAutoHideAsync().catch(() => {});

const MINIMUM_LAUNCH_MS = 800;

function GuardedStack() {
  const { state } = useAuth();
  const [fontsLoaded, fontError] = useFonts({ Inter_400Regular, Inter_500Medium, Inter_700Bold });
  const [launchReady, setLaunchReady] = useState(false);
  const [minimumElapsed, setMinimumElapsed] = useState(false);
  const [startupFinished, setStartupFinished] = useState(false);
  const onLaunchReady = useCallback(() => setLaunchReady(true), []);

  useEffect(() => {
    if (!launchReady) return;
    let active = true;
    let timer: ReturnType<typeof setTimeout> | undefined;
    void SplashScreen.hideAsync().catch(() => {}).then(() => {
      if (active) timer = setTimeout(() => setMinimumElapsed(true), MINIMUM_LAUNCH_MS);
    });
    return () => { active = false; if (timer !== undefined) clearTimeout(timer); };
  }, [launchReady]);
  useEffect(() => {
    if (minimumElapsed && state.kind !== 'loading') setStartupFinished(true);
  }, [minimumElapsed, state.kind]);
  useEffect(() => {
    if (fontError) void SplashScreen.hideAsync().catch(() => {});
  }, [fontError]);

  if (fontError) return <View style={{ flex: 1, backgroundColor: theme.cream, justifyContent: 'center', padding: 24 }}>
    <StatusBar style="dark" />
    <Text accessibilityRole="alert" style={{ color: theme.ink, textAlign: 'center' }}>
      LocalLoop could not load its fonts. Please restart the app.
    </Text>
  </View>;
  if (!fontsLoaded) return null;
  if (!startupFinished) return <LaunchScreen onReady={onLaunchReady} />;
  if (state.kind === 'loading') return <ScreenLoading />;
  return <SavedEventsProvider>
    <StatusBar style="dark" />
    <Stack screenOptions={{ headerShown: false, contentStyle: { backgroundColor: theme.cream } }}>
      <Stack.Screen name="index" />
      <Stack.Protected guard={state.kind === 'signedOut'}>
        <Stack.Screen name="login" />
        <Stack.Screen name="register" />
      </Stack.Protected>
      <Stack.Protected guard={state.kind === 'signedIn'}>
        <Stack.Screen name="account-settings" />
      </Stack.Protected>
      <Stack.Protected guard={state.kind === 'signedIn' && state.profile.role === 'participant'}>
        <Stack.Screen name="participant-home" />
        <Stack.Screen name="explore" />
        <Stack.Screen name="event/[id]" />
        <Stack.Screen name="registration/[id]" />
        <Stack.Screen name="registration-result" />
        <Stack.Screen name="my-events" />
        <Stack.Screen name="participation/[id]" />
        <Stack.Screen name="cancel-registration/[id]" />
        <Stack.Screen name="reconfirmation/[id]" />
        <Stack.Screen name="participant-profile" />
        <Stack.Screen name="participant-notifications" />
      </Stack.Protected>
      <Stack.Protected guard={state.kind === 'signedIn' && state.profile.role === 'organizer'}>
        <Stack.Screen name="organizer-home" />
        <Stack.Screen name="organizer-events" />
        <Stack.Screen name="organizer-insights" />
        <Stack.Screen name="organizer-profile" />
        <Stack.Screen name="organizer-event/new" />
        <Stack.Screen name="organizer-event/[id]" />
        <Stack.Screen name="organizer-event/edit/[id]" />
        <Stack.Screen name="organizer-event/edit-published/[id]" />
        <Stack.Screen name="organizer-event/participants/[id]" />
        <Stack.Screen name="organizer-event/reconfirmation/[id]" />
        <Stack.Screen name="organizer-event/checkin/[id]" />
        <Stack.Screen name="organizer-event/audience/[id]" />
        <Stack.Screen name="organizer-event/evidence/[id]" />
      </Stack.Protected>
    </Stack>
  </SavedEventsProvider>;
}

export default function RootLayout() {
  return <AuthProvider><GuardedStack /></AuthProvider>;
}

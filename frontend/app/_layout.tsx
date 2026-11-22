import React from 'react';
import { Stack } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import { useFonts, Inter_400Regular, Inter_700Bold } from '@expo-google-fonts/inter';
import { AuthProvider, useAuth } from '../src/auth/AuthProvider';
import { ScreenLoading } from '../src/ui/Elements';
import { theme } from '../src/theme';
import { SavedEventsProvider } from '../src/participant/SavedEvents';

function GuardedStack() {
  const { state } = useAuth();
  const [fontsLoaded, fontError] = useFonts({ Inter_400Regular, Inter_700Bold });
  if (!fontsLoaded && !fontError) return <ScreenLoading />;
  if (fontError) throw fontError;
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

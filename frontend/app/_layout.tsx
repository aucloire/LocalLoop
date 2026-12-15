import React, { useCallback, useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { Stack } from 'expo-router/js-stack';
import { useNavigation } from 'expo-router';
import { CommonActions, useIsFocused } from 'expo-router/react-navigation';
import { StatusBar } from 'expo-status-bar';
import { useFonts, Inter_400Regular, Inter_500Medium, Inter_700Bold } from '@expo-google-fonts/inter';
import * as SplashScreen from 'expo-splash-screen';
import { AuthProvider, useAuth } from '../src/auth/AuthProvider';
import { LaunchScreen } from '../src/ui/LaunchScreen';
import { theme } from '../src/theme';
import { sessionIdentity, sessionRouteAllowed } from '../src/lib/contracts';
import SessionLanding from '../src/auth/SessionLanding';
import { SavedEventsProvider } from '../src/participant/SavedEvents';

void SplashScreen.preventAutoHideAsync().catch(() => {});

const MINIMUM_LAUNCH_MS = 800;

/** Keep every route declared, but never mount a screen outside its verified session. */
function SessionRoute({ name, children }: { name: string; children: React.ReactNode }) {
  const { state } = useAuth();
  const navigation = useNavigation();
  const focused = useIsFocused();
  const identity = sessionIdentity(state);
  const [initialIdentity] = useState(() => identity);
  const sessionChanged = identity !== initialIdentity;
  const allowed = sessionRouteAllowed(name, state);
  const showLanding = name !== 'index' && (!allowed || sessionChanged);

  useEffect(() => {
    if (!focused || state.kind === 'loading' || (!showLanding && !sessionChanged)) return;
    const current = navigation.getState();
    if (!current || current.stale !== false || !current.routeNames.includes('index')) return;
    if (current.index === 0 && current.routes.length === 1 && current.routes[0].name === 'index') return;
    // SDK 58 does not accept partial RESET states. Preserve the complete
    // navigator metadata and let its router mint a fresh key for index.
    navigation.dispatch({
      ...CommonActions.reset({ ...current, index: 0, routes: [{ name: 'index' }], history: [] }),
      target: current.key,
    });
  }, [focused, state.kind, identity, sessionChanged, showLanding, navigation]);

  // Render usable content immediately, even if a navigation action is delayed.
  // Old and unauthorized screens are unmounted, not merely hidden by an overlay.
  if (showLanding) return <SessionLanding />;
  return <>{children}</>;
}

const sessionScreenLayout: NonNullable<React.ComponentProps<typeof Stack>['screenLayout']> =
  ({ route, children }) => <SessionRoute name={route.name}>{children}</SessionRoute>;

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
  return <SavedEventsProvider>
    <StatusBar style="dark" />
    {/* The navigator remains mounted and its route list never changes with auth. */}
    <Stack detachInactiveScreens={false} activityEnabled={false}
      screenLayout={sessionScreenLayout}
      screenOptions={{ headerShown: false, animation: 'none', cardStyle: { backgroundColor: theme.cream } }}>
      <Stack.Screen name="index" />
      <Stack.Screen name="login" />
      <Stack.Screen name="register" />
      <Stack.Screen name="account-settings" />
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
    </Stack>
  </SavedEventsProvider>;
}

export default function RootLayout() {
  return <AuthProvider><GuardedStack /></AuthProvider>;
}

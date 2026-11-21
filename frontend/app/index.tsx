import React from 'react';
import { Redirect } from 'expo-router';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { useAuth } from '../src/auth/AuthProvider';
import { destination } from '../src/lib/contracts';
import { theme } from '../src/theme';
import { PrimaryButton, ScreenLoading } from '../src/ui/Elements';

export default function Index() {
  const { state, retry, signOut } = useAuth();
  if (state.kind === 'loading') return <ScreenLoading />;
  if (state.kind === 'signedOut') return <Redirect href="/login" />;
  if (state.kind === 'signedIn') return <Redirect href={destination(state.profile.role)} />;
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

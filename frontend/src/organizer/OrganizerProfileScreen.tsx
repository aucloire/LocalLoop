import React, { useState } from 'react';
import Ionicons from '@expo/vector-icons/Ionicons';
import { useRouter } from 'expo-router';
import { Alert, Pressable, StyleSheet, Text, View } from 'react-native';
import { useAuth } from '../auth/AuthProvider';
import { theme } from '../theme';
import { Header, OrganizerShell } from './Components';
export function OrganizerProfileScreen() {
  const router = useRouter();
  const { state, signOut } = useAuth();
  const [busy, setBusy] = useState(false);
  const name = state.kind === 'signedIn' ? state.profile.full_name || 'Organizer' : 'Organizer';
  const email = state.kind === 'signedIn' ? state.profile.email : '';
  const ask = () => Alert.alert('Sign out of LocalLoop?', 'You can log in again using your account.', [
    { text: 'Stay logged in', style: 'cancel' },
    { text: 'Sign out', style: 'destructive', onPress: () => { setBusy(true); void signOut().catch(() => {
      Alert.alert('Could not sign out', 'Please try again.');
    }).finally(() => setBusy(false)); } },
  ]);
  return <OrganizerShell tab="Profile">
    <Header title="Profile & Settings" subtitle="Manage your organizer account." />
    <View style={styles.card}><Text style={styles.title}>{name}</Text><Text style={styles.email}>{email}</Text></View>
    <View style={styles.card}><Text style={styles.title}>Account type</Text><Text style={styles.email}>Organizer</Text></View>
    <Pressable accessibilityRole="button" onPress={() => router.push('/account-settings')} style={styles.card}>
      <Text style={styles.title}>Account settings</Text><Text style={styles.email}>Edit your profile ›</Text>
    </Pressable>
    <Pressable accessibilityRole="button" accessibilityState={{ disabled: busy }} disabled={busy} onPress={ask} style={styles.signOut}>
      <Ionicons name="log-out-outline" size={22} color={theme.danger}/><Text style={styles.signOutText}>Sign out</Text>
    </Pressable>
  </OrganizerShell>;
}
const styles = StyleSheet.create({
  card: { borderWidth: 1, borderColor: theme.border, borderRadius: 17, backgroundColor: theme.surface, padding: 17, gap: 8 },
  title: { fontFamily: theme.fontBold, fontSize: 16, color: theme.ink },
  email: { fontFamily: theme.fontRegular, fontSize: 13, color: theme.muted },
  signOut: { borderWidth: 1, borderColor: theme.danger, borderRadius: 17, paddingHorizontal: 17, minHeight: 62,
    gap: 12, flexDirection: 'row', alignItems: 'center', backgroundColor: '#FFF1F2' },
  signOutText: { fontFamily: theme.fontBold, fontSize: 14, color: theme.danger },
});

import React, { useState } from 'react';
import Ionicons from '@expo/vector-icons/Ionicons';
import { useRouter } from 'expo-router';
import { ActivityIndicator, Alert, Pressable, StyleSheet, Text, View } from 'react-native';
import { useAuth } from '../auth/AuthProvider';
import { theme } from '../theme';
import { BrandHeader } from '../ui/Elements';
import { ParticipantShell } from './Components';
export function ProfileScreen() {
  const router = useRouter();
  const { state, signOut } = useAuth();
  const [signingOut, setSigningOut] = useState(false);
  function confirmSignOut() {
    if (signingOut) return;
    Alert.alert('Sign out of LocalLoop?', 'You can log in again using your account.', [
      { text: 'Stay logged in', style: 'cancel' },
      { text: 'Sign out', style: 'destructive', onPress: () => {
        setSigningOut(true);
        void signOut().catch(() => Alert.alert('Sign out failed', 'Please try again.')).finally(() => setSigningOut(false));
      } },
    ]);
  }
  const name = state.kind === 'signedIn' ? state.profile.full_name || 'LocalLoop member' : 'LocalLoop member';
  const email = state.kind === 'signedIn' ? state.profile.email : '';
  return <ParticipantShell tab="Profile">
    <BrandHeader title="Profile & Settings" subtitle="Manage your LocalLoop account." />
    <View style={styles.profile}><Text style={styles.name}>Hello, {name}</Text><Text style={styles.email}>{email}</Text></View>
    <View style={styles.row}><Text style={styles.label}>Account type</Text><Text style={styles.value}>Participant</Text></View>
    <Pressable style={styles.row} onPress={() => router.push('/account-settings')} accessibilityRole="button">
      <Text style={styles.label}>Account settings</Text><Text style={styles.value}>Edit profile ›</Text>
    </Pressable>
    <Pressable style={styles.row} onPress={() => router.push('/participant-notifications')} accessibilityRole="button">
      <Text style={styles.label}>Notifications</Text><Text style={styles.value}>›</Text>
    </Pressable>
    <Pressable style={({ pressed }) => [styles.signOut, (pressed || signingOut) && styles.pressed]}
      onPress={confirmSignOut} disabled={signingOut} accessibilityRole="button"
      accessibilityLabel="Sign out" accessibilityHint="Opens a confirmation dialog before signing out"
      accessibilityState={{ disabled: signingOut, busy: signingOut }}>
      <View style={styles.signOutContent}>
        <Ionicons name="log-out-outline" size={21} color={theme.danger} />
        <Text style={styles.signOutLabel}>Sign out</Text>
      </View>
      {signingOut ? <ActivityIndicator color={theme.danger} size="small" /> : null}
    </Pressable>
  </ParticipantShell>;
}
const styles = StyleSheet.create({
  profile: { borderWidth: 1, borderColor: theme.border, borderRadius: 17, padding: 16, backgroundColor: theme.surface, gap: 10 },
  name: { fontFamily: theme.fontBold, fontSize: 20, color: theme.ink },
  email: { fontFamily: theme.fontRegular, fontSize: 13, color: theme.muted },
  row: { borderWidth: 1, borderColor: theme.border, borderRadius: 17, minHeight: 62, paddingHorizontal: 17, backgroundColor: theme.surface, flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  label: { fontFamily: theme.fontBold, fontSize: 13, color: theme.ink },
  value: { fontFamily: theme.fontRegular, fontSize: 13, color: theme.muted },
  signOut: { marginTop: 12, borderWidth: 1, borderColor: theme.danger, borderRadius: 17, minHeight: 62, paddingHorizontal: 17, backgroundColor: '#FFF1F2', flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  signOutContent: { flexDirection: 'row', alignItems: 'center', gap: 12 },
  signOutLabel: { fontFamily: theme.fontBold, fontSize: 14, color: theme.danger },
  pressed: { opacity: 0.7 },
});

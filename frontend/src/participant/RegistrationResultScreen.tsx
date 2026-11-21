import React from 'react';
import { useLocalSearchParams, useRouter } from 'expo-router';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { PrimaryButton } from '../ui/Elements';
import { theme } from '../theme';
import { ParticipantShell, ScreenHeaderBack } from './Components';

export function RegistrationResultScreen() {
  const params = useLocalSearchParams<{ status?: string; eventId?: string; title?: string }>();
  const waitlisted = params.status === 'waitlisted';
  const router = useRouter();
  return <ParticipantShell>
    <ScreenHeaderBack title={waitlisted ? 'You are on the waitlist!' : 'Registration successful!'}
      subtitle={waitlisted ? 'Registration received, but your spot is not confirmed.' : 'Your participation status has been saved.'} />
    {waitlisted ? <>
      <View style={styles.waitlist}>
        <View style={styles.waitlistBadge}><Text style={styles.badgeText}>WAITLISTED</Text></View>
        <Text style={styles.title}>{params.title || 'Your activity'}</Text>
        <Text style={styles.body}>The event is currently full. We will notify you if a spot becomes available.</Text>
        <Text style={styles.waitlistLabel}>Waitlist position and offer deadlines will appear in My Events.</Text>
      </View>
      <View style={styles.tip}><Text style={styles.tipTitle}>What happens next?</Text>
        <Text style={styles.tipBody}>An available spot may be offered to you. Accept before its stated deadline.</Text></View>
      <View style={styles.grow}/>
      <PrimaryButton label="View My Events" onPress={() => router.replace('/my-events')} />
      <Pressable onPress={() => router.replace('/explore')} style={styles.secondary} accessibilityRole="button"><Text style={styles.secondaryText}>Explore other activities</Text></Pressable>
    </> : <>
      <View style={styles.card}>
        <View style={styles.confirmedBadge}><Text style={styles.badgeText}>Confirmed</Text></View>
        <Text style={styles.title}>Your spot is confirmed</Text>
        <Text style={styles.body}>You can find this event in My Events. Check notifications for updates.</Text>
      </View>
      <PrimaryButton label="View My Events" onPress={() => router.replace('/my-events')} />
      <Text style={styles.caption}>For full events, you may be added to the waitlist.</Text>
    </>}
  </ParticipantShell>;
}
const styles = StyleSheet.create({
  card: { borderWidth: 1, borderColor: theme.border, borderRadius: 17, backgroundColor: theme.surface, padding: 16, gap: 13 },
  confirmedBadge: { alignSelf: 'flex-start', backgroundColor: theme.paleBlue, borderWidth: 1, borderColor: theme.border, borderRadius: 16, paddingHorizontal: 13, paddingVertical: 6 },
  waitlistBadge: { alignSelf: 'flex-start', backgroundColor: theme.yellow, borderRadius: 16, paddingHorizontal: 12, paddingVertical: 8 },
  badgeText: { color: theme.blue, fontFamily: theme.fontBold, fontSize: 11 },
  title: { color: theme.ink, fontFamily: theme.fontBold, fontSize: 19, lineHeight: 24 },
  body: { color: theme.muted, fontFamily: theme.fontRegular, fontSize: 13, lineHeight: 19 },
  caption: { color: theme.muted, fontFamily: theme.fontRegular, fontSize: 13, lineHeight: 19 },
  waitlist: { backgroundColor: theme.surface, borderWidth: 1, borderColor: theme.border, borderRadius: 20, padding: 22, gap: 14 },
  waitlistLabel: { color: theme.blue, fontFamily: theme.fontBold, fontSize: 11, lineHeight: 18 },
  tip: { backgroundColor: theme.paleBlue, borderRadius: 16, borderWidth: 1, borderColor: theme.border, padding: 16, gap: 10 },
  tipTitle: { color: theme.blue, fontFamily: theme.fontBold, fontSize: 14 },
  tipBody: { color: theme.ink, fontFamily: theme.fontRegular, fontSize: 12, lineHeight: 16 },
  grow: { height: 130 },
  secondary: { backgroundColor: '#F77279', borderRadius: 25, height: 50, alignItems: 'center', justifyContent: 'center', borderWidth: 1, borderColor: theme.border },
  secondaryText: { color: '#FFFFFF', fontFamily: theme.fontBold, fontSize: 14 },
});

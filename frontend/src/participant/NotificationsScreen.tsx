import React, { useCallback, useState } from 'react';
import { useFocusEffect, useRouter } from 'expo-router';
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from 'react-native';
import { useAuth } from '../auth/AuthProvider';
import { request, userFacingError } from '../api/client';
import { theme } from '../theme';
import { EmptyState, ErrorState, ParticipantShell, ScreenHeaderBack } from './Components';
import { formatEventDate } from './api';
type NotificationItem = { id: number; event_id: number; kind: string; title: string; message: string; created_at: string; read_at: string | null };
export function NotificationsScreen() {
  const router = useRouter();
  const { state } = useAuth();
  const token = state.kind === 'signedIn' ? state.stored.token : '';
  const [items, setItems] = useState<NotificationItem[]>([]);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const load = useCallback(async () => {
    setBusy(true); setError(null);
    try { setItems((await request<{ items: NotificationItem[] }>('/api/notifications/me', { token })).items); }
    catch (failure) { setError(userFacingError(failure)); }
    finally { setBusy(false); }
  }, [token]);
  useFocusEffect(useCallback(() => { void load(); }, [load]));
  async function openNotification(notification: NotificationItem) {
    try {
      if (!notification.read_at) await request(`/api/notifications/me/${notification.id}/read`, { method: 'PATCH', token });
    } catch { /* Opening detail must remain possible if read receipt fails. */ }
    if (notification.kind === 'event_cancelled' || notification.kind === 'seat_offer') {
      router.push('/my-events');
    } else {
      router.push({ pathname: '/event/[id]', params: { id: String(notification.event_id) } });
    }
  }
  return <ParticipantShell>
    <ScreenHeaderBack title="Notifications" subtitle="Updates about your activities." />
    {busy ? <ActivityIndicator color={theme.blue} /> : error ? <ErrorState message={error} retry={() => void load()} /> :
      items.length ? items.map(n => <Pressable style={[styles.row, !n.read_at && styles.unread]} key={n.id} onPress={() => void openNotification(n)} accessibilityRole="button">
        <Text style={styles.title}>{n.title}</Text>
        <Text style={styles.message}>{n.message}</Text>
        <Text style={styles.time}>{formatEventDate(n.created_at)}</Text>
      </Pressable>) : <EmptyState message="No notifications yet." />}
  </ParticipantShell>;
}
const styles = StyleSheet.create({
  row: { backgroundColor: theme.surface, borderRadius: 17, borderWidth: 1, borderColor: theme.border, padding: 16, gap: 8 },
  unread: { backgroundColor: theme.paleBlue },
  title: { fontFamily: theme.fontBold, color: theme.ink, fontSize: 13 },
  message: { fontFamily: theme.fontRegular, color: theme.muted, fontSize: 13, lineHeight: 18 },
  time: { fontFamily: theme.fontRegular, color: theme.muted, fontSize: 11 },
});

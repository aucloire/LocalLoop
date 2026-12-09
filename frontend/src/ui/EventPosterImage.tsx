import React, { useRef, useState } from 'react';
import { ActivityIndicator, Image, PanResponder, Pressable, StyleSheet, Text, View } from 'react-native';
import Ionicons from '@expo/vector-icons/Ionicons';
import { theme } from '../theme';
import { apiBaseUrl } from '../api/client';
import type { PosterCrop } from '../organizer/posterApi';
import { draggedPosterCrop, posterGeometry, type PosterSize } from './posterGeometry';

export function EventPosterImage({ eventId, file, crop, uri, token, onCrop, fit = 'cover' }: {
  eventId?: number; file?: string | null; crop: PosterCrop; uri?: string | null;
  token?: string; onCrop?: (crop: PosterCrop) => void; fit?: 'cover' | 'contain';
}) {
  const source = uri || (file && eventId ? `${apiBaseUrl()}/api/${token ? 'organizer/events' : 'events'}/${eventId}/poster?v=${encodeURIComponent(file)}` : null);
  if (!source) return null;
  return <PosterFrame key={source} source={source} token={uri ? undefined : token} crop={crop} onCrop={onCrop} fit={fit}/>;
}

function PosterFrame({ source, token, crop, onCrop, fit }: {
  source: string; token?: string; crop: PosterCrop; onCrop?: (crop: PosterCrop) => void; fit: 'cover' | 'contain';
}) {
  const [frame, setFrame] = useState<PosterSize>({ width: 1, height: 1 });
  const [imageSize, setImageSize] = useState<PosterSize>({ width: 1, height: 1 });
  const [status, setStatus] = useState<'loading' | 'ready' | 'error'>('loading');
  const [attempt, setAttempt] = useState(0);
  const latest = useRef({ crop, onCrop, frame, imageSize, fit });
  latest.current = { crop, onCrop, frame, imageSize, fit };
  const initial = useRef(crop);
  const pan = useRef(PanResponder.create({
    onStartShouldSetPanResponder: () => false,
    onMoveShouldSetPanResponder: (_event, gesture) =>
      !!latest.current.onCrop && Math.abs(gesture.dx) + Math.abs(gesture.dy) > 4,
    onMoveShouldSetPanResponderCapture: (_event, gesture) =>
      !!latest.current.onCrop && Math.abs(gesture.dx) + Math.abs(gesture.dy) > 4,
    onPanResponderGrant: () => { initial.current = latest.current.crop; },
    onPanResponderMove: (_event, gesture) => {
      const { onCrop: update, frame: viewport, imageSize: natural, fit: mode } = latest.current;
      if (!update || mode !== 'cover') return;
      update(draggedPosterCrop(viewport, natural, initial.current, gesture.dx, gesture.dy));
    },
  })).current;
  const { width, height, left, top } = posterGeometry(frame, imageSize, crop, fit);
  return <View
    onLayout={e => {
      const width = Math.max(1, e.nativeEvent.layout.width);
      const height = Math.max(1, e.nativeEvent.layout.height);
      setFrame(old => old.width === width && old.height === height ? old : { width, height });
    }}
    style={styles.frame} {...(onCrop && status === 'ready' ? pan.panHandlers : {})}>
    <Image key={attempt}
      source={{ uri: source, ...(token ? { headers: { Authorization: `Bearer ${token}` } } : {}) }}
      onError={() => setStatus('error')}
      onLoad={e => {
        const { width, height } = e.nativeEvent.source;
        if (width > 0 && height > 0) {
          setImageSize(old => old.width === width && old.height === height ? old : { width, height });
        }
        setStatus('ready');
      }}
      resizeMode="stretch"
      style={[styles.image, { width, height, left, top }]} />
    {status === 'loading' ? <View pointerEvents="none" style={styles.overlay}><ActivityIndicator color={theme.blue}/></View> : null}
    {status === 'error' ? <View style={styles.overlay} pointerEvents={onCrop ? 'auto' : 'none'}>
      <Ionicons name="image-outline" size={22} color={theme.muted}/>
      {onCrop ? <><Text style={styles.error}>Could not load poster</Text>
        <Pressable accessibilityRole="button" onPress={() => { setStatus('loading'); setAttempt(old => old + 1); }} style={styles.retry}>
          <Text style={styles.retryLabel}>Retry</Text>
        </Pressable></> : null}
    </View> : null}
  </View>;
}
const styles = StyleSheet.create({
  frame: { width: '100%', height: '100%', overflow: 'hidden', backgroundColor: '#D7F3FF' },
  image: { position: 'absolute' },
  overlay: { ...StyleSheet.absoluteFill, backgroundColor: theme.paleBlue, alignItems: 'center', justifyContent: 'center', gap: 4 },
  error: { color: theme.ink, fontFamily: theme.fontRegular, fontSize: 11 },
  retry: { backgroundColor: theme.surface, borderWidth: 1, borderColor: theme.border, borderRadius: 16, paddingHorizontal: 14, minHeight: 32, justifyContent: 'center' },
  retryLabel: { fontFamily: theme.fontBold, color: theme.blue, fontSize: 12 },
});

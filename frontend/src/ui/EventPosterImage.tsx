import React, { useRef, useState } from 'react';
import { Image, PanResponder, StyleSheet, View } from 'react-native';
import { apiBaseUrl } from '../api/client';
import type { PosterCrop } from '../organizer/posterApi';

const clamp = (value: number) => Math.max(0, Math.min(1, value));
export function EventPosterImage({ eventId, file, crop, uri, token, onCrop, fit = 'cover' }: {
  eventId?: number; file?: string | null; crop: PosterCrop; uri?: string | null;
  token?: string; onCrop?: (crop: PosterCrop) => void; fit?: 'cover' | 'contain';
}) {
  const [size, setSize] = useState({ width: 1, height: 1 });
  const latest = useRef({ crop, onCrop, size });
  latest.current = { crop, onCrop, size };
  const initial = useRef(crop);
  const pan = useRef(PanResponder.create({
    onStartShouldSetPanResponder: () => !!latest.current.onCrop,
    onMoveShouldSetPanResponder: () => !!latest.current.onCrop,
    onPanResponderGrant: () => { initial.current = latest.current.crop; },
    onPanResponderMove: (_event, gesture) => {
      const { crop: current, onCrop: update, size: frame } = latest.current;
      if (!update) return;
      const factor = Math.max(0.12, current.zoom - 1);
      update({ ...current,
        focus_x: clamp(initial.current.focus_x - gesture.dx / (factor * frame.width)),
        focus_y: clamp(initial.current.focus_y - gesture.dy / (factor * frame.height)) });
    },
  })).current;
  const source = uri || (file && eventId ? `${apiBaseUrl()}/api/${token ? 'organizer/events' : 'events'}/${eventId}/poster?v=${file}` : null);
  if (!source) return null;
  const dx = (0.5 - crop.focus_x) * Math.max(0, crop.zoom - 1) * size.width;
  const dy = (0.5 - crop.focus_y) * Math.max(0, crop.zoom - 1) * size.height;
  return <View onLayout={e => setSize({ width: Math.max(1, e.nativeEvent.layout.width), height: Math.max(1, e.nativeEvent.layout.height) })}
    style={styles.frame} {...(onCrop ? pan.panHandlers : {})}>
    <Image source={{ uri: source, ...(token && !uri ? { headers: { Authorization: `Bearer ${token}` } } : {}) }}
      resizeMode={fit} style={[styles.image, fit === 'cover' && {
        transform: [{ translateX: dx }, { translateY: dy }, { scale: crop.zoom }],
      }]} />
  </View>;
}
const styles = StyleSheet.create({
  frame: { width: '100%', height: '100%', overflow: 'hidden', backgroundColor: '#D7F3FF' },
  image: { width: '100%', height: '100%' },
});

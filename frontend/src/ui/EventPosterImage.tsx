import React, { useRef, useState } from 'react';
import { Image, PanResponder, StyleSheet, View } from 'react-native';
import { apiBaseUrl } from '../api/client';
import type { PosterCrop } from '../organizer/posterApi';
import { draggedPosterCrop, posterGeometry, type PosterSize } from './posterGeometry';

export function EventPosterImage({ eventId, file, crop, uri, token, onCrop, fit = 'cover' }: {
  eventId?: number; file?: string | null; crop: PosterCrop; uri?: string | null;
  token?: string; onCrop?: (crop: PosterCrop) => void; fit?: 'cover' | 'contain';
}) {
  const [frame, setFrame] = useState<PosterSize>({ width: 1, height: 1 });
  const [imageSize, setImageSize] = useState<PosterSize>({ width: 1, height: 1 });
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
  const source = uri || (file && eventId ? `${apiBaseUrl()}/api/${token ? 'organizer/events' : 'events'}/${eventId}/poster?v=${file}` : null);
  if (!source) return null;
  const { width, height, left, top } = posterGeometry(frame, imageSize, crop, fit);
  return <View
    onLayout={e => {
      const width = Math.max(1, e.nativeEvent.layout.width);
      const height = Math.max(1, e.nativeEvent.layout.height);
      setFrame(old => old.width === width && old.height === height ? old : { width, height });
    }}
    style={styles.frame} {...(onCrop ? pan.panHandlers : {})}>
    <Image
      source={{ uri: source, ...(token && !uri ? { headers: { Authorization: `Bearer ${token}` } } : {}) }}
      onLoad={e => {
        const { width, height } = e.nativeEvent.source;
        if (width > 0 && height > 0) {
          setImageSize(old => old.width === width && old.height === height ? old : { width, height });
        }
      }}
      resizeMode="stretch"
      style={[styles.image, { width, height, left, top }]} />
  </View>;
}
const styles = StyleSheet.create({
  frame: { width: '100%', height: '100%', overflow: 'hidden', backgroundColor: '#D7F3FF' },
  image: { position: 'absolute' },
});

import React from 'react';
import Ionicons from '@expo/vector-icons/Ionicons';
import * as ImagePicker from 'expo-image-picker';
import { Alert, Pressable, StyleSheet, Text, View } from 'react-native';
import { theme } from '../theme';
import { EventPosterImage } from '../ui/EventPosterImage';
import type { PosterCrop } from './posterApi';

const bound = (v: number) => Math.max(1, Math.min(2, Math.round(v * 10) / 10));
export function PosterPicker({ uri, posterFile, eventId, token, publicPoster = false, crop, onPick, onRemove, onCrop }: {
  uri: string | null; posterFile: string | null; eventId: number | null; token: string; publicPoster?: boolean;
  crop: PosterCrop; onPick(uri: string): void; onRemove(): void; onCrop(crop: PosterCrop): void;
}) {
  const select = async () => {
    try {
      const result = await ImagePicker.launchImageLibraryAsync({ mediaTypes: ['images'], quality: 0.85 });
      if (!result.canceled && result.assets[0]) {
        const asset = result.assets[0];
        if (asset.fileSize && asset.fileSize > 3 * 1024 * 1024) {
          Alert.alert('Poster is too large', 'Choose an image smaller than 3 MB.');
        } else onPick(asset.uri);
      }
    } catch { Alert.alert('Unable to open photos', 'Please try selecting the poster again.'); }
  };
  const chosen = !!(uri || posterFile);
  return <View style={styles.group}>
    <Text style={styles.title}>Event poster (optional)</Text>
    {chosen ? <>
      <View style={styles.preview}>
        <EventPosterImage uri={uri} file={posterFile} eventId={eventId ?? undefined}
          token={!uri && !publicPoster ? token : undefined} crop={crop} onCrop={onCrop}/>
      </View>
      <Text style={styles.help}>Drag to adjust the crop.</Text>
      <View style={styles.zoom}>
        <Text style={styles.zoomLabel}>Zoom: {crop.zoom.toFixed(1)}×</Text>
        <Pressable accessibilityRole="button" accessibilityLabel="Zoom out" disabled={crop.zoom <= 1}
          onPress={() => onCrop({ ...crop, zoom: bound(crop.zoom - 0.1) })} style={styles.zoomButton}>
          <Ionicons name="remove" color={theme.blue} size={20}/></Pressable>
        <Pressable accessibilityRole="button" accessibilityLabel="Zoom in" disabled={crop.zoom >= 2}
          onPress={() => onCrop({ ...crop, zoom: bound(crop.zoom + 0.1) })} style={styles.zoomButton}>
          <Ionicons name="add" color={theme.blue} size={20}/></Pressable>
      </View>
      <View style={styles.actions}>
        <Pressable accessibilityRole="button" onPress={() => { void select(); }} style={styles.action}>
          <Text style={styles.actionLabel}>Replace image</Text></Pressable>
        <Pressable accessibilityRole="button" onPress={onRemove} style={styles.action}>
          <Text style={styles.actionLabel}>Remove poster</Text></Pressable>
      </View>
    </> : <Pressable accessibilityRole="button" onPress={() => { void select(); }} style={styles.empty}>
      <Ionicons name="image-outline" size={26} color={theme.blue}/>
      <Text style={styles.actionLabel}>Choose image from gallery</Text>
      <Text style={styles.help}>JPG, PNG or WebP · Up to 3 MB</Text>
    </Pressable>}
  </View>;
}
const styles = StyleSheet.create({
  group: { gap: 10 }, title: { fontFamily: theme.fontBold, color: theme.ink, fontSize: 13 },
  preview: { width: 170, height: 95, alignSelf: 'center', borderRadius: 15, overflow: 'hidden', borderColor: theme.border, borderWidth: 1 },
  empty: { height: 124, borderRadius: 16, borderColor: theme.border, borderWidth: 1, backgroundColor: theme.paleBlue,
    justifyContent: 'center', alignItems: 'center', gap: 8 },
  help: { fontFamily: theme.fontRegular, color: theme.muted, fontSize: 11 },
  zoom: { flexDirection: 'row', alignItems: 'center', gap: 10 },
  zoomLabel: { flex: 1, color: theme.blue, fontFamily: theme.fontBold, fontSize: 13 },
  zoomButton: { height: 38, width: 44, borderRadius: 18, borderWidth: 1, borderColor: theme.border,
    backgroundColor: theme.paleBlue, alignItems: 'center', justifyContent: 'center' },
  actions: { flexDirection: 'row', gap: 12 },
  action: { padding: 12, backgroundColor: theme.surface, borderRadius: 16, borderWidth: 1, borderColor: theme.border },
  actionLabel: { color: theme.blue, fontFamily: theme.fontBold, fontSize: 12 },
});

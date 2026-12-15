import React, { useEffect, useState } from 'react';
import { Image, StyleSheet, Text, View } from 'react-native';
import { StatusBar } from 'expo-status-bar';
import { theme } from '../theme';
import { accentGeometry, launchDesign, launchGeometry } from './launchGeometry';

const illustration = require('../../assets/brand/launch-illustration.png');
const accents = require('../../assets/brand/launch-accents.png');
const ALL_IMAGES_LOADED = 7;

export function LaunchScreen({ onReady }: { onReady: () => void }) {
  const [size, setSize] = useState({ width: 0, height: 0 });
  const [loaded, setLoaded] = useState(0);
  const { width, height } = size;
  const markLoaded = (flag: number) => setLoaded(current => current | flag);

  useEffect(() => {
    if (width > 0 && height > 0 && loaded === ALL_IMAGES_LOADED) onReady();
  }, [width, height, loaded, onReady]);
  useEffect(() => {
    const timer = setTimeout(onReady, 4000);
    return () => clearTimeout(timer);
  }, [onReady]);

  const readyToLayout = width > 0 && height > 0;
  const { scale, accentScale, lockupLeft, lockupTop } = launchGeometry(width, height);
  const asset = Image.resolveAssetSource(accents);
  const accent = accentGeometry(asset?.width ?? launchDesign.width, asset?.height ?? launchDesign.height);
  const bandHeight = launchDesign.accentBand * accentScale;
  const referenceHeight = launchDesign.height * accentScale;
  const referenceWidth = launchDesign.width * accentScale;
  const accentStyle = {
    width: accent.width * accentScale,
    height: accent.height * accentScale,
    left: accent.left * accentScale,
    transform: [{ rotate: `${accent.rotation}deg` as const }],
  };

  return <View style={styles.screen} onLayout={({ nativeEvent: { layout } }) => {
    setSize(current => current.width === layout.width && current.height === layout.height
      ? current : { width: layout.width, height: layout.height });
  }}>
    <StatusBar hidden />
    {readyToLayout ? <>
      <View pointerEvents="none" style={[styles.band, { top: 0, right: 0, width: referenceWidth, height: bandHeight }]}>
        <Image source={accents} accessible={false} fadeDuration={0} resizeMode="contain"
          onLoadEnd={() => markLoaded(1)} style={[styles.accent, accentStyle, { top: accent.top * accentScale }]} />
      </View>
      <View pointerEvents="none" style={[styles.band, { bottom: 0, left: 0, width: referenceWidth, height: bandHeight }]}>
        <Image source={accents} accessible={false} fadeDuration={0} resizeMode="contain"
          onLoadEnd={() => markLoaded(2)} style={[styles.accent, accentStyle,
            { top: accent.top * accentScale - (referenceHeight - bandHeight) }]} />
      </View>
      <View accessible accessibilityLabel="LocalLoop. Find local events. Meet your people."
        style={[styles.lockup, { left: lockupLeft, top: lockupTop, width: launchDesign.illustrationWidth * scale }]}>
        <Image source={illustration} accessible={false} fadeDuration={0} resizeMode="contain"
          onLoadEnd={() => markLoaded(4)} style={{ width: launchDesign.illustrationWidth * scale, height: launchDesign.illustrationHeight * scale }} />
        <Text allowFontScaling={false} numberOfLines={1} style={[styles.wordmark, {
          fontSize: 46 * scale, lineHeight: 56 * scale, letterSpacing: -1.15 * scale, marginTop: 14 * scale,
        }]}>localloop.</Text>
        <Text allowFontScaling={false} numberOfLines={1} style={[styles.tagline, {
          fontSize: 15 * scale, lineHeight: 22 * scale, marginTop: 8 * scale,
        }]}>Find local events. Meet your people.</Text>
      </View>
    </> : null}
  </View>;
}

const styles = StyleSheet.create({
  screen: { flex: 1, overflow: 'hidden', backgroundColor: theme.cream },
  band: { position: 'absolute', overflow: 'hidden' },
  accent: { position: 'absolute' },
  lockup: { position: 'absolute', alignItems: 'center' },
  wordmark: { fontFamily: theme.fontBold, color: theme.blue, includeFontPadding: false, textAlign: 'center' },
  tagline: { fontFamily: theme.fontMedium, color: theme.ink, includeFontPadding: false, textAlign: 'center' },
});

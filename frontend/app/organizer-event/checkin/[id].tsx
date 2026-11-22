import React from 'react';
import { useLocalSearchParams } from 'expo-router';
import { CheckInScreen } from '../../../src/organizer/CheckInScreen';
export default function CheckInRoute() {
  const { id } = useLocalSearchParams<{ id: string }>();
  return <CheckInScreen id={Number(id)} />;
}

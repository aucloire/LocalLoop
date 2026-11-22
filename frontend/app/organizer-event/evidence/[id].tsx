import React from 'react';
import { useLocalSearchParams } from 'expo-router';
import { EventEvidenceScreen } from '../../../src/organizer/EventEvidenceScreen';
export default function EventEvidenceRoute() {
  const { id } = useLocalSearchParams<{ id: string }>();
  return <EventEvidenceScreen id={Number(id)} />;
}

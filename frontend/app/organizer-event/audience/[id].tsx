import React from 'react';
import { useLocalSearchParams } from 'expo-router';
import { EventAudienceInsightsScreen } from '../../../src/organizer/EventAudienceInsightsScreen';
export default function AudienceInsightsRoute() {
  const { id } = useLocalSearchParams<{ id: string }>();
  return <EventAudienceInsightsScreen id={Number(id)} />;
}

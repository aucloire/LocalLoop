import React from 'react';
import { useLocalSearchParams } from 'expo-router';
import { EventOverviewScreen } from '../../src/organizer/EventOverviewScreen';
export default function OrganizerEventOverview() {
  const { id } = useLocalSearchParams<{ id: string }>();
  return <EventOverviewScreen id={Number(id)}/>;
}

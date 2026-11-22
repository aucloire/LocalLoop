import React from 'react';
import { useLocalSearchParams } from 'expo-router';
import { ParticipantManagementScreen } from '../../../src/organizer/ParticipantManagementScreen';

export default function OrganizerParticipantsRoute() {
  const { id } = useLocalSearchParams<{ id: string }>();
  return <ParticipantManagementScreen id={Number(id)} />;
}

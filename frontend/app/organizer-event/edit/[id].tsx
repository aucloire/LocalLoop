import React from 'react';
import { useLocalSearchParams } from 'expo-router';
import { EventWizardScreen } from '../../../src/organizer/EventWizardScreen';
export default function OrganizerEditDraft() {
  const { id } = useLocalSearchParams<{ id: string }>();
  return <EventWizardScreen eventId={Number(id)}/>;
}

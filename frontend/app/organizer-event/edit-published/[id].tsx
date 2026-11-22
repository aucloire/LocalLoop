import React from 'react';
import { useLocalSearchParams } from 'expo-router';
import { PublishedEventEditorScreen } from '../../../src/organizer/PublishedEventEditorScreen';

export default function EditPublishedEvent() {
  const { id } = useLocalSearchParams<{ id: string }>();
  return <PublishedEventEditorScreen id={Number(id)}/>;
}

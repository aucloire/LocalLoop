import React from 'react';
import { useLocalSearchParams } from 'expo-router';
import { ReconfirmationManagementScreen } from '../../../src/organizer/ReconfirmationManagementScreen';
export default function ReconfirmationRoute() {
  const { id } = useLocalSearchParams<{ id: string }>();
  return <ReconfirmationManagementScreen id={Number(id)} />;
}

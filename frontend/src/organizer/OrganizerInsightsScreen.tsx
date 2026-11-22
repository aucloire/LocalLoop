import React from 'react';
import { Header, InfoCard, OrganizerShell } from './Components';
export function OrganizerInsightsScreen() {
  return <OrganizerShell tab="Insights"><Header title="Audience Insights" subtitle="Understand your community's participation." />
    <InfoCard title="Insights are coming next" tint="blue">The next organizer milestone will connect attendance and aggregate audience statistics to this screen.</InfoCard>
  </OrganizerShell>;
}

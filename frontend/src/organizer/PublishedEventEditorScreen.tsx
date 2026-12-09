import React, { useCallback, useState } from 'react';
import { Alert, Text } from 'react-native';
import { useFocusEffect, useRouter } from 'expo-router';
import { useAuth } from '../auth/AuthProvider';
import { BrandHeader, FormField } from '../ui/Elements';
import { CategoryPicker } from './CategoryPicker';
import { PosterPicker } from './PosterPicker';
import { defaultPosterCrop, type PosterCrop } from './posterApi';
import { uploadEventPoster, removeEventPoster, updatePosterFraming } from './api';
import { DateTimePicker } from './DateTimePicker';
import { VenuePlanning } from './VenuePlanning';
import { updateFormField, venuePayload } from './eventForm';
import { ActionButton, ErrorNotice, InfoCard, LabeledField, Loading, OrganizerShell, organizerStyles } from './Components';
import { emptyForm, formFromEvent, getOrganizerEvent, organizerError,
  toWibIso, updatePublishedEvent, validateForm, type EventForm, type OrganizerEvent } from './api';
import { jakartaDay } from '../participant/filterDates';

export function PublishedEventEditorScreen({ id }: { id: number }) {
  const router = useRouter();
  const { state } = useAuth();
  const token = state.kind === 'signedIn' ? state.stored.token : '';
  const [event, setEvent] = useState<OrganizerEvent | null>(null);
  const [form, setForm] = useState<EventForm>(emptyForm);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [posterUri, setPosterUri] = useState<string | null>(null);
  const [posterFile, setPosterFile] = useState<string | null>(null);
  const [posterCrop, setPosterCrop] = useState<PosterCrop>(defaultPosterCrop);
  const [posterRemoved, setPosterRemoved] = useState(false);
  const [posterDirty, setPosterDirty] = useState(false);
  const update = <K extends keyof EventForm>(key: K, value: EventForm[K]) => {
    setForm(current => updateFormField(current, key, value));
    setError(null);
  };
  const load = useCallback(async () => {
    if (!token || !Number.isSafeInteger(id) || id <= 0) {
      setError('Invalid event ID.'); setLoading(false); return;
    }
    setLoading(true); setError(null);
    try {
      const result = await getOrganizerEvent(id, token);
      if (result.status !== 'published' || !result.starts_at || new Date(result.starts_at).getTime() <= Date.now()) {
        setError('Only upcoming published events can be edited.'); return;
      }
      setEvent(result);
      setForm(formFromEvent(result));
      setPosterFile(result.poster_file); setPosterUri(null); setPosterRemoved(false);
      setPosterCrop({ focus_x: result.poster_focus_x, focus_y: result.poster_focus_y, zoom: result.poster_zoom });
      setPosterDirty(false);
    } catch (failure) { setError(organizerError(failure)); }
    finally { setLoading(false); }
  }, [id, token]);
  useFocusEffect(useCallback(() => { void load(); }, [load]));
  const save = () => {
    if (!event || saving || !token) return;
    const validation = validateForm(form, 1, jakartaDay()) || validateForm(form, 2, jakartaDay());
    if (validation) { setError(validation); return; }
    let starts: string; let ends: string;
    try { starts = toWibIso(form.day, form.startTime); ends = toWibIso(form.day, form.endTime); }
    catch (failure) { setError(organizerError(failure)); return; }
    const changes = {
      title: form.title.trim(), category: form.category.trim() || null,
      description: form.description.trim() || null,
      starts_at: starts, ends_at: ends, ...venuePayload(form),
    };
    const logisticsChanged = new Date(starts).getTime() !== new Date(event.starts_at!).getTime()
      || new Date(ends).getTime() !== new Date(event.ends_at!).getTime()
      || changes.location !== event.location || changes.latitude !== (event.latitude ?? null)
      || changes.longitude !== (event.longitude ?? null) || changes.venue_type !== (event.venue_type ?? null)
      || changes.courtslot_facility_id !== (event.courtslot_facility_id ?? null);
    const perform = async () => {
      setSaving(true); setError(null);
      try {
        if (posterRemoved) await removeEventPoster(id, token);
        else if (posterUri) {
          await uploadEventPoster(id, posterUri, token);
          await updatePosterFraming(id, posterCrop, token);
        } else if (posterFile && posterDirty) await updatePosterFraming(id, posterCrop, token);
        await updatePublishedEvent(id, changes, token);
        router.replace({ pathname: '/organizer-event/[id]', params: { id: String(id) } });
      } catch (failure) { setError(organizerError(failure)); }
      finally { setSaving(false); }
    };
    if (logisticsChanged) {
      Alert.alert('Notify registered participants?',
        'Changing the schedule or location will send an in-app notification to confirmed and waitlisted participants.', [
          { text: 'Keep editing', style: 'cancel' },
          { text: 'Save and notify', onPress: () => { void perform(); } },
        ]);
    } else { void perform(); }
  };
  return <OrganizerShell>
    <BrandHeader title="Edit event" subtitle="Update an upcoming published activity." onBack={() => router.back()}/>
    {loading ? <Loading/> : error && !event ? <ErrorNotice message={error} retry={() => void load()}/> : event ? <>
      <InfoCard title="Published event" tint="blue">Changes to the date, time or venue will notify registered participants.</InfoCard>
      <FormField label="Event name" placeholder="Activity name" value={form.title} onChangeText={v => update('title', v)} maxLength={200}/>
      <CategoryPicker value={form.category} onChange={v => update('category', v)}/>
      <FormField label="Description" placeholder="Describe the activity" value={form.description} onChangeText={v => update('description', v)} maxLength={2000}/>
      <PosterPicker uri={posterUri} posterFile={posterRemoved ? null : posterFile} eventId={id} token={token} crop={posterCrop}
        onPick={uri => { setPosterUri(uri); setPosterRemoved(false); setPosterDirty(true); }}
        onRemove={() => { setPosterUri(null); setPosterFile(null); setPosterRemoved(true); setPosterDirty(false); }}
        onCrop={crop => { setPosterCrop(crop); setPosterDirty(true); }}/>
      <DateTimePicker label="Event date" mode="date" placeholder="Select a date" value={form.day} onChange={v => update('day', v)}/>
      <DateTimePicker label="Start time" mode="time" placeholder="Select a time" value={form.startTime} onChange={v => update('startTime', v)}/>
      <DateTimePicker label="End time" mode="time" placeholder="Select a time" value={form.endTime} onChange={v => update('endTime', v)}/>
      <LabeledField label={form.format === 'online' ? 'Meeting link' : 'Location / Venue'}
        placeholder="Enter a venue or meeting link" value={form.location} onChangeText={v => update('location', v)} maxLength={240} clearable editable={!saving}/>
      {form.format === 'in_person' ? <VenuePlanning form={form} token={token} disabled={saving}
        onChange={value => { setForm(value); setError(null); }}/> : null}
      <Text style={organizerStyles.helper}>Capacity, waitlist and registration settings cannot be changed after publishing.</Text>
      <ErrorNotice message={error}/>
      <ActionButton label="Save changes" onPress={save} busy={saving} />
    </> : null}
  </OrganizerShell>;
}

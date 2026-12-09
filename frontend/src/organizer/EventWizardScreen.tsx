import React, { useCallback, useState } from 'react';
import Ionicons from '@expo/vector-icons/Ionicons';
import { useFocusEffect, useRouter } from 'expo-router';
import { Alert, Pressable, StyleSheet, Switch, Text, View } from 'react-native';
import { useAuth } from '../auth/AuthProvider';
import { jakartaDay, displayDay } from '../participant/filterDates';
import { theme } from '../theme';
import { ActionButton, ErrorNotice, InfoCard, LabeledField, Loading, OrganizerShell, organizerStyles } from './Components';
import { BrandHeader, FormField } from '../ui/Elements';
import { DateTimePicker } from './DateTimePicker';
import { VenuePlanning } from './VenuePlanning';
import { MAX_INTEREST_QUESTIONS, updateFormField, validateInterestQuestion } from './eventForm';
import { CategoryPicker } from './CategoryPicker';
import { PosterPicker } from './PosterPicker';
import { defaultPosterCrop, type PosterCrop } from './posterApi';
import { uploadEventPoster, removeEventPoster, updatePosterFraming } from './api';
import { addInterestQuestion, createDraft, emptyForm, formFromEvent, getInterestQuestions,
  getOrganizerEvent, organizerError, publishDraft, toEventPayload, updateDraft, validateForm, type EventForm, type InterestQuestion } from './api';

const stepHeaders = [
  { title: 'Create Event', subtitle: 'Step 1 of 4 · Basic information' },
  { title: 'Schedule & location', subtitle: 'Set when and where your activity happens.' },
  { title: 'Registration settings', subtitle: 'Decide how participants can join.' },
  { title: 'Review & publish', subtitle: 'Check all event details before publishing.' },
] as const;
export function EventWizardScreen({ eventId }: { eventId?: number }) {
  const router = useRouter();
  const { state } = useAuth();
  const token = state.kind === 'signedIn' ? state.stored.token : '';
  const [id, setId] = useState<number | null>(eventId ?? null);
  const [form, setForm] = useState<EventForm>(emptyForm);
  const [step, setStep] = useState(1);
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(!!eventId);
  const [error, setError] = useState<string | null>(null);
  const [existingQuestions, setExistingQuestions] = useState<InterestQuestion[]>([]);
  const [hasChanges, setHasChanges] = useState(false);
  const [posterUri, setPosterUri] = useState<string | null>(null);
  const [posterFile, setPosterFile] = useState<string | null>(null);
  const [posterRemoved, setPosterRemoved] = useState(false);
  const [posterCrop, setPosterCrop] = useState<PosterCrop>(defaultPosterCrop);
  const [posterDirty, setPosterDirty] = useState(false);
  const update = <K extends keyof EventForm>(key: K, value: EventForm[K]) => {
    setForm(current => updateFormField(current, key, value)); setHasChanges(true); setError(null);
  };
  const load = useCallback(async () => {
    if (!eventId || !token) return;
    setLoading(true); setError(null);
    try {
      const [event, questions] = await Promise.all([getOrganizerEvent(eventId, token), getInterestQuestions(eventId, token)]);
      if (event.status !== 'draft') { setError('Only draft events can be edited.'); return; }
      setForm(formFromEvent(event)); setExistingQuestions(questions.items); setHasChanges(false);
      setPosterFile(event.poster_file); setPosterUri(null); setPosterRemoved(false);
      setPosterCrop({ focus_x: event.poster_focus_x, focus_y: event.poster_focus_y, zoom: event.poster_zoom });
      setPosterDirty(false); setId(eventId);
    } catch (failure) { setError(organizerError(failure)); }
    finally { setLoading(false); }
  }, [eventId, token]);
  useFocusEffect(useCallback(() => { void load(); }, [load]));
  const goBack = () => {
    if (busy) return;
    if (step > 1) { setStep(v => v - 1); setError(null); return; }
    if (!hasChanges) { router.back(); return; }
    Alert.alert('Discard unsaved changes?', 'Changes you have not saved will be lost.', [
      { text: 'Keep editing', style: 'cancel' },
      { text: 'Discard changes', style: 'destructive', onPress: () => router.back() },
    ]);
  };
  const advance = () => {
    try {
      const issue = validateForm(form, step, jakartaDay()) || (step === 3 ? validateInterestQuestion(form, existingQuestions) : null);
      if (issue) { setError(issue); return; }
      setError(null); setStep(current => Math.min(current + 1, 4));
    } catch (failure) { setError(organizerError(failure)); }
  };
  const submit = async (publish: boolean) => {
    if (busy || loading || !token) return;
    try {
      const questionIssue = validateInterestQuestion(form, existingQuestions);
      if (questionIssue) { setError(questionIssue); return; }
      // Publishing requires valid input on all four steps, even if an old draft was loaded.
      const scheduleEntered = Boolean(form.day || form.startTime || form.endTime || form.location.trim());
      for (const current of publish || scheduleEntered ? [1, 2, 3] : [1]) {
        if (!publish && current === 3 && !form.interestPrompt.trim() && !form.interestOptions.trim() && !form.deadline) {
          // A partial draft can omit scheduling/registration, but its capacity must still be valid.
          if (!/^[1-9]\d*$/.test(form.capacity)) { setError('Enter a positive capacity.'); return; }
          continue;
        }
        const issue = validateForm(form, current, jakartaDay());
        if (issue) { setError(`Step ${current}: ${issue}`); return; }
      }
      if (!publish && !scheduleEntered && (form.interestPrompt.trim() || form.interestOptions.trim() || form.deadline)) {
        setError('Set the event schedule before saving registration questions or a deadline.'); return;
      }
      setError(null); setBusy(true);
      const payload = toEventPayload(form);
      let target = id;
      if (target) await updateDraft(target, payload, token);
      else {
        const result = await createDraft(payload, token);
        target = result.id; setId(target);
      }
      if (posterRemoved) {
        await removeEventPoster(target, token);
        setPosterRemoved(false);
      } else if (posterUri) {
        const uploaded = await uploadEventPoster(target, posterUri, token);
        setPosterFile(uploaded.poster_file); setPosterUri(null);
        await updatePosterFraming(target, posterCrop, token);
        setPosterDirty(false);
      } else if (posterFile && posterDirty) {
        await updatePosterFraming(target, posterCrop, token);
        setPosterDirty(false);
      }
      // Existing questions are immutable. Recover if a question was saved but its response was lost.
      if (form.interestPrompt.trim()) {
        const prompt = form.interestPrompt.trim();
        const options = form.interestOptions.split(',').map(option => option.trim());
        let question: InterestQuestion;
        try {
          question = await addInterestQuestion(target, prompt, options, token);
        } catch (failure) {
          const latest = await getInterestQuestions(target, token).catch(() => null);
          const saved = latest?.items.find(item => item.prompt === prompt &&
            item.options.length === options.length && item.options.every((option, index) => option === options[index]));
          if (!saved) throw failure;
          question = saved;
        }
        setExistingQuestions(previous => previous.some(item => item.id === question.id) ? previous : [...previous, question]);
        setForm(previous => ({ ...previous, interestPrompt: '', interestOptions: '' }));
      }
      if (publish) await publishDraft(target, token);
      setHasChanges(false);
      router.replace({ pathname: '/organizer-event/[id]', params: { id: String(target) } });
    } catch (failure) {
      // Keep the created draft ID if question creation or publishing fails; retry updates it, never creates a duplicate.
      setError(organizerError(failure));
    } finally { setBusy(false); }
  };
  const incomplete = !form.title.trim();
  const header = eventId && step === 1
    ? { title: 'Edit draft', subtitle: 'Continue editing an unpublished event.' }
    : stepHeaders[step - 1];
  return <OrganizerShell>
    <BrandHeader title={header.title} subtitle={header.subtitle} onBack={goBack} />
    {loading ? <Loading/> : <>
      {eventId && step === 1 ? <View style={styles.draftBadge}><Text style={styles.draftText}>DRAFT</Text></View> : null}
      <View style={styles.progressBlock}>
        <View style={styles.progressTrack}><View style={[styles.progressFill, { width: `${step * 25}%` }]} /></View>
        <Text style={styles.progressLabel}>STEP {step} OF 4</Text>
      </View>
      {step === 1 ? <>
        <FormField label="Event name" placeholder="Activity name" value={form.title} onChangeText={v => update('title', v)} maxLength={200}/>
        <CategoryPicker value={form.category} onChange={v => update('category', v)}/>
        <FormField label="Description" placeholder="Describe what participants will do" value={form.description} onChangeText={v => update('description', v)} maxLength={2000}/>
        <PosterPicker uri={posterUri} posterFile={posterRemoved ? null : posterFile} eventId={id} token={token} crop={posterCrop}
          onPick={uri => { setPosterUri(uri); setPosterRemoved(false); setPosterDirty(true); setHasChanges(true); }}
          onRemove={() => { setPosterUri(null); setPosterFile(null); setPosterRemoved(true); setPosterDirty(false); setHasChanges(true); }}
          onCrop={crop => { setPosterCrop(crop); setPosterDirty(true); setHasChanges(true); }}/>
        <View style={styles.formGroup}><Text style={styles.label}>Format</Text>
          <View style={styles.formatRow}>
            {(['in_person','online'] as const).map(value => <Pressable key={value} accessibilityRole="radio" accessibilityState={{ selected: form.format === value }}
              onPress={() => update('format', value)} style={[styles.formatChoice, form.format === value && styles.formatSelected]}>
              <Text style={styles.formatLabel}>{value === 'in_person' ? 'In person' : 'Online'}</Text>
              <Ionicons name={form.format === value ? 'checkmark-circle' : 'ellipse-outline'} color={theme.blue} size={19}/>
            </Pressable>)}
          </View>
        </View>
        {eventId ? <InfoCard title="Editing a draft" tint="blue">Changes update the existing draft. No new event is created.</InfoCard> : null}
      </> : null}
      {step === 2 ? <>
        <DateTimePicker label="Start date" mode="date" placeholder="Select a date" value={form.day} onChange={v => update('day', v)}/>
        <DateTimePicker label="Start time" mode="time" placeholder="Select a time" value={form.startTime} onChange={v => update('startTime', v)}/>
        <DateTimePicker label="End time" mode="time" placeholder="Select a time" value={form.endTime} onChange={v => update('endTime', v)}/>
        <LabeledField label={form.format === 'online' ? 'Meeting link' : 'Location / Venue'}
          placeholder={form.format === 'online' ? 'Optional meeting link' : 'Enter location or venue'}
          value={form.location} onChangeText={v => update('location', v)} maxLength={240} clearable editable={!busy}/>
        {form.format === 'in_person' ? <VenuePlanning form={form} token={token} disabled={busy}
          onChange={value => { setForm(value); setHasChanges(true); setError(null); }}/> : null}
        <InfoCard title="Scheduling reminder" tint="yellow">All times use WIB (UTC+7). Events must start in the future and end on the same day.</InfoCard>
      </> : null}
      {step === 3 ? <>
        <LabeledField label="Capacity" placeholder="40 participants" value={form.capacity} onChangeText={v => update('capacity', v)} keyboardType="number-pad" maxLength={7}/>
        <DateTimePicker label="Registration deadline (optional)" mode="date" placeholder="Select a closing date" value={form.deadline} onChange={v => update('deadline', v)}/>
        <Text style={organizerStyles.helper}>Registration closes at 23:59 WIB on the selected date. Leave blank for no deadline.</Text>
        {form.deadline ? <ActionButton label="Clear deadline" kind="secondary" onPress={() => update('deadline', '')}/> : null}
        <Text style={organizerStyles.bold}>Interest questions ({existingQuestions.length}/{MAX_INTEREST_QUESTIONS})</Text>
        {existingQuestions.map(q => <View key={q.id} style={styles.questions}>
          <Text style={organizerStyles.bold}>{q.prompt}</Text>
          {q.options.map(option => <Text key={option} style={organizerStyles.helper}>• {option}</Text>)}
        </View>)}
        {existingQuestions.length < MAX_INTEREST_QUESTIONS ? <>
          <LabeledField label="Registration question (optional)" placeholder="What are you most interested in?" value={form.interestPrompt}
            onChangeText={v => update('interestPrompt', v)} maxLength={240} editable={!busy}/>
          <LabeledField label="Answer options" placeholder="Networking, Learning, Practice" value={form.interestOptions}
            onChangeText={v => update('interestOptions', v)} maxLength={486} editable={!busy}/>
          <Text style={organizerStyles.helper}>Add 2–6 distinct comma-separated options. Save and reopen the draft to add another question.</Text>
        </> : <Text style={organizerStyles.helper}>Question limit reached. Saved questions cannot be edited.</Text>}
        <View style={[styles.choiceCard, { backgroundColor: theme.paleBlue }]}>
          <View style={styles.choiceText}><Text style={styles.choiceTitle}>Waitlist</Text>
            <Text style={styles.choiceCaption}>When capacity is reached, new participants can join the waitlist.</Text></View>
          <Switch value={form.waitlist} onValueChange={v => update('waitlist', v)} accessibilityLabel="Enable waitlist"
            trackColor={{ true: theme.blue }} thumbColor="#FFFFFF"/>
        </View>
        <InfoCard title="Attendance reconfirmation" tint="pink">You can request participant responses before the event from Event Management.</InfoCard>
      </> : null}
      {step === 4 ? <>
        <InfoCard title={form.title || 'Untitled event'} tint="pink">{form.category || 'Activity'} · {form.format === 'in_person' ? 'In person' : 'Online'} · {form.location || 'Location TBA'}</InfoCard>
        <InfoCard title="Schedule" tint="yellow">{form.day ? displayDay(form.day) : 'Date TBA'} · {form.startTime || '--:--'}–{form.endTime || '--:--'} WIB</InfoCard>
        <InfoCard title="Registration" tint="blue">{form.capacity} spots · Waitlist {form.waitlist ? 'enabled' : 'disabled'}{form.deadline ? ` · Closes ${displayDay(form.deadline)}` : ''}</InfoCard>
        {existingQuestions.length || form.interestPrompt.trim() ? <View style={styles.questions}>
          <Text style={organizerStyles.bold}>Interest questions</Text>
          {existingQuestions.map(q => <View key={q.id} style={{ gap: 4 }}><Text style={organizerStyles.bold}>{q.prompt}</Text>
            <Text style={organizerStyles.helper}>{q.options.join(' · ')}</Text></View>)}
          {form.interestPrompt.trim() ? <View style={{ gap: 4 }}><Text style={organizerStyles.bold}>{form.interestPrompt.trim()}</Text>
            <Text style={organizerStyles.helper}>{form.interestOptions.split(',').map(option => option.trim()).join(' · ')}</Text></View> : null}
        </View> : null}
        <InfoCard title="Before you publish">Review your cancellation rules and participant communication. Published events can receive controlled corrections before they start.</InfoCard>
      </> : null}
      <ErrorNotice message={error}/>
      {step < 4 ? <ActionButton label={['Continue to Schedule', 'Continue to Registration →', 'Continue to Review →'][step - 1]} onPress={advance} disabled={busy || incomplete}/> :
        <ActionButton label={eventId ? 'Publish this draft' : 'Publish event'} onPress={() => void submit(true)} busy={busy} disabled={incomplete}/>}
      <ActionButton label={eventId ? 'Save changes to draft' : 'Save as draft'} kind="secondary" onPress={() => void submit(false)} busy={busy} disabled={incomplete}/>
    </>}
  </OrganizerShell>;
}
const styles = StyleSheet.create({
  draftBadge: { width: 96, height: 28, borderRadius: 14, backgroundColor: theme.yellow, alignItems: 'center', justifyContent: 'center' },
  draftText: { fontFamily: theme.fontBold, color: theme.blue, fontSize: 11 },
  progressBlock: { gap: 8 }, progressTrack: { backgroundColor: theme.paleBlue, height: 8, borderRadius: 5, overflow: 'hidden' },
  progressFill: { height: 8, backgroundColor: '#F77279', borderRadius: 5 },
  progressLabel: { fontFamily: theme.fontBold, color: theme.blue, fontSize: 11 },
  formGroup: { gap: 9 }, label: { color: theme.ink, fontFamily: theme.fontBold, fontSize: 13 },
  formatRow: { flexDirection: 'row', gap: 10 },
  formatChoice: { minHeight: 54, flex: 1, borderRadius: 16, borderWidth: 1, borderColor: theme.border,
    paddingHorizontal: 12, alignItems: 'center', justifyContent: 'space-between', flexDirection: 'row', backgroundColor: theme.surface },
  formatSelected: { backgroundColor: theme.paleBlue },
  formatLabel: { fontFamily: theme.fontRegular, color: theme.ink, fontSize: 13 },
  choiceCard: { minHeight: 89, borderRadius: 17, borderWidth: 1, borderColor: theme.border, padding: 16, gap: 8,
    flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  choiceText: { flex: 1, gap: 8 }, choiceTitle: { fontFamily: theme.fontBold, color: theme.blue, fontSize: 14 },
  choiceCaption: { fontFamily: theme.fontRegular, color: theme.ink, fontSize: 12, lineHeight: 17 },
  questions: { padding: 12, borderRadius: 12, backgroundColor: theme.paleBlue, gap: 7 },
});

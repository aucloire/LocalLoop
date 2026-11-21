# LocalLoop Audience Insights & Evidence — API guide

Audience Insights supports the organizer's **O08 Audience Insights** and **O09 Event Evidence** screens. It separates *registration*, *reconfirmation*, *actual check-in*, and *voluntary interest answers*. These measures do not predict attendance or guarantee sponsorship results.

## Organizer: configure interest questions on a draft

With the owning organizer's bearer JWT:

```http
POST /api/events/12/interest-questions
Authorization: Bearer <ORGANIZER_JWT>
Content-Type: application/json

{
  "prompt": "What part of the event interests you most?",
  "options": ["Networking", "Workshop", "Community activities"]
}
```

Response: `201` with `id`, `event_id`, `prompt`, and `options`. An event may have at most **three** optional single-choice questions, with **2–6 distinct options** each. Questions can be added **only while the event is a draft**; publishing freezes the question set so historic answers remain meaningful.

- `GET /api/organizer/events/{event_id}/interest-questions` — organizer views own draft or published questions (bearer JWT required)
- `GET /api/events/{event_id}/interest-questions` — publicly lists questions for published events, for the registration form (no JWT required)

## Participant: optionally consent and answer during registration

Participants can register without answering any questions (the existing `{}` request remains valid). To opt in:

```http
POST /api/events/12/registrations
Authorization: Bearer <PARTICIPANT_JWT>
Content-Type: application/json

{
  "join_waitlist": false,
  "interest_consent": true,
  "interest_answers": [
    {"question_id": 3, "answer": "Networking"}
  ]
}
```

`interest_consent` must explicitly be `true` when `interest_answers` is nonempty. Answers must match a question and option belonging to the selected event. Invalid answers fail validation **without creating a registration**, and answer records are inserted atomically with registration. The response still returns only registration ID, event ID, and registration status. Neither participant lists nor public/partner event APIs disclose answers.

**Withdraw consent:** `DELETE /api/registrations/me/{registration_id}/interest-answers` permanently erases that participant's optional answers. This works even after registration cancellation and is idempotent. Only the owner of the registration can erase its answers; no organizer can erase or retrieve individual answers through these endpoints.

## Organizer: audience summary and evidence

Both endpoints require an organizer bearer JWT and check **event ownership**:

- `GET /api/events/{event_id}/audience-summary` — metrics for the organizer dashboard and Audience Insights screen
- `GET /api/events/{event_id}/audience-evidence` — an owner-only aggregate for preparing external evidence, **not** a public sponsor-facing endpoint

Example fields (illustrative):

```json
{
  "event_id": 12,
  "event_title": "Bandung Community Day",
  "event_status": "published",
  "total_registrations": 18,
  "confirmed": 15,
  "waitlisted": 2,
  "cancelled": 1,
  "checked_in": 10,
  "attendance_eligible": 15,
  "attendance_rate_percent": 66.67,
  "no_show": 5,
  "reconfirmed_attending": 9,
  "reconfirmed_not_attending": 1,
  "reconfirmed_unsure": 1,
  "reconfirmation_unanswered": 4,
  "registration_trend": [{"date": "2026-12-01", "registrations": 18}],
  "interest_population": "active_confirmed_and_waitlisted",
  "interest_min_group_size": 5,
  "interests": [
    {
      "question_id": 3,
      "prompt": "What part of the event interests you most?",
      "suppressed": true,
      "respondents": null,
      "option_counts": null
    }
  ]
}
```

**Interpret the counts correctly:**

- `total_registrations` includes confirmed, waitlisted and cancelled registration records, not unique lifetime users.
- `reconfirmed_*` and `reconfirmation_unanswered` consider **currently confirmed** registrations only. Intention is not attendance.
- `checked_in` counts actual organizer check-in records, including a participant who later cancelled. `attendance_eligible` counts currently confirmed registrations plus checked-in registrations that were later cancelled, avoiding attendance rates above 100%.
- `attendance_rate_percent` and `no_show` are `null` until a **published event has ended**. They are also `null` for cancelled events. A null rate is **not** 0% attendance.
- `registration_trend` is daily counts of registration records, including subsequently cancelled records; this is not an interest-response trend.
- Interest aggregates use **only explicitly consented answers** from currently confirmed or waitlisted registrations. Cancelled registrations do not contribute to these distributions.

### Privacy threshold

For each interest question, LocalLoop **suppresses the entire answer distribution** if either:

1. Fewer than five consenting active registrations answered the question; or
2. Any non-empty answer option has fewer than five respondents.

When suppressed, both `respondents` and `option_counts` are `null`—do not display them as zero, or infer them using registration totals. No individual interest answers, email addresses, names or participant IDs appear in these report responses. This threshold is a conservative MVP safeguard, **not a formal differential-privacy guarantee**. Organizers remain responsible for safe use of exported evidence and must not try to infer participants' interests from repeated snapshots.

Do not expose these JWT-protected reports through the `X-API-Key` partner catalog. Aeriva and CourtSlot receive published event metadata only.

## Database upgrade

**Schema version 5** adds `interest_questions` and `interest_responses` tables; migration preserves existing event, account, and participation records. Stop Uvicorn, back up the actual SQLite file and run `python -m app.cli.migrate --database <path>` from the `backend` directory. Check the result with `--check`; startup will reject a version-4 database until explicitly migrated.

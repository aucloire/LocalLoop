# Audience insights and evidence

LocalLoop separates registration, reconfirmation, actual check-in and optional interest responses. The organizer's Audience Insights and Event Evidence screens use owner-scoped aggregate endpoints, not access to individual interest answers.

## Configure a draft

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

Success is `201` with `id`, `event_id`, `prompt` and `options`. Use actual event IDs. The event can have at most three optional single-choice questions, each with a nonblank prompt (up to 240 characters) and two to six distinct options (1–80 characters each). Questions are added only to drafts. Saved questions are immutable; publication freezes the set.

- `GET /api/organizer/events/{event_id}/interest-questions`: authenticated owning organizer.
- `GET /api/events/{event_id}/interest-questions`: public questions for a published event.

The mobile event wizard shows existing options, validates question limits and allows one new question per draft save. Reopen the draft to add another before publishing.

## Register with optional consent

A participant can register without answers. To opt in, retrieve the published questions first, then submit matching question IDs and option strings:

```http
POST /api/events/12/registrations
Authorization: Bearer <PARTICIPANT_JWT>
Content-Type: application/json

{
  "join_waitlist": true,
  "interest_consent": true,
  "interest_answers": [
    {"question_id": 3, "answer": "Networking"}
  ]
}
```

IDs and values above are illustrative. Nonempty answers require explicit `interest_consent: true`; the API validates event/question/option relationships and persists valid answers atomically with registration. Invalid answers do not create a registration. The mobile screen fetches actual questions and sends no selected answers without consent. Registration is still possible when questions are skipped.

Participants may permanently erase their optional answers via `DELETE /api/registrations/me/{registration_id}/interest-answers`, including after cancellation. It is idempotent and owner-only. This is an API capability; do not assume a dedicated mobile withdrawal screen exists.

## Organizer reports

Both routes require a bearer JWT and event ownership:

| GET endpoint | Purpose |
| --- | --- |
| `/api/events/{event_id}/audience-summary` | Audience metrics for organizer UI |
| `/api/events/{event_id}/audience-evidence` | Owner-only aggregate evidence; not a public sponsor API |

| Field or group | Interpretation |
| --- | --- |
| `total_registrations`, `confirmed`, `waitlisted`, `cancelled` | Registration records by current status, not lifetime unique users |
| `reconfirmed_*`, `reconfirmation_unanswered` | Current confirmed registrations only; intention is not attendance |
| `checked_in` | Actual check-ins, including later-cancelled registrations |
| `attendance_eligible` | Current confirmed plus checked-in later-cancelled registrations |
| `attendance_rate_percent`, `no_show` | Null until a published event ends; also null for cancelled events |
| `registration_trend` | Daily registration counts including later cancellations |
| `interest_population` | `active_confirmed_and_waitlisted` |
| `interest_min_group_size`, `interests` | Privacy threshold and per-question aggregate distributions |

An example suppressed distribution:

```json
{
  "question_id": 3,
  "prompt": "What part of the event interests you most?",
  "suppressed": true,
  "respondents": null,
  "option_counts": null
}
```

## Privacy rules

Only explicitly consented answers from currently confirmed or waitlisted registrations contribute. The entire distribution is suppressed if fewer than five consenting active registrations answered the question, or if any nonempty option has fewer than five respondents. Suppressed counts are null, not zero. Do not infer them from registration totals or repeated report snapshots. No raw answers, participant IDs, names or emails appear in audience report responses. This threshold is a conservative safeguard, not formal differential privacy or a prediction of attendance or sponsorship outcomes.

Neither the public catalog nor `X-API-Key` partner endpoints expose these reports or individual answers. See [Core setup and database migrations](../../backend/README.md) and the runtime OpenAPI schema for details.

# In-app notifications

Private, account-scoped notifications stored in SQLite in the same transaction as their triggering lifecycle action. LocalLoop has no device push, email delivery, scheduled notification service or public inbox. Notification messages are not authoritative event or registration state.

## Notification types

| Kind | Trigger |
| --- | --- |
| `registration_confirmed` | A registration is confirmed |
| `registration_waitlisted` | A participant joins a waitlist |
| `seat_offer` | A seat is offered to a waitlisted participant |
| `offer_accepted` | A pending seat offer is accepted |
| `event_cancelled` | An event is cancelled with active registrations |
| `event_updated` | A controlled published-event change notifies affected participants |
| `checked_in` | Organizer records attendance |
| `reconfirmation_reminder` | Organizer requests an unanswered confirmed participant's reconfirmation |

Domain transitions use unique deduplication keys; repeating an idempotent action does not duplicate notifications. Seat offers include an `offer_id`; check the current offer status and expiry before accepting through `POST /api/waitlist-offers/{offer_id}/accept`. A notification does not guarantee an offer is still valid.

## Read the inbox

```http
GET /api/notifications/me?unread_only=false&limit=50
Authorization: Bearer <ACCOUNT_JWT>
```

Requires an active participant or organizer account. `unread_only` defaults to false; `limit` ranges from 1–100 and defaults to 50. Newest messages are returned first. `unread_count` counts all unread messages independent of the limit.

```json
{
  "items": [
    {
      "id": 31,
      "event_id": 7,
      "offer_id": 8,
      "kind": "seat_offer",
      "title": "A seat is available",
      "message": "Accept your offer before it expires.",
      "created_at": "2026-12-01T10:15:00Z",
      "read_at": null
    }
  ],
  "unread_count": 1
}
```

Illustrative IDs and timestamps. GET/PATCH responses use `Cache-Control: private, no-store`. Only the recipient can read or modify a notification.

## Mark a notification read

```http
PATCH /api/notifications/me/31/read
Authorization: Bearer <ACCOUNT_JWT>
```

Returns the updated notification with UTC `read_at`. Repeated calls retain the first read time. Missing and other users' notifications both return `404 NOTIFICATION_NOT_FOUND`.

## Request attendance reconfirmation

```http
POST /api/events/7/reconfirmation-reminders
Authorization: Bearer <ORGANIZER_JWT>
```

The event must be owned by the organizer, published and not finished. Only currently confirmed registrations without a response are eligible. Returns counts such as `{"eligible":12,"created":12}`; a repeat may return `{"eligible":12,"created":0}`. An unanswered reminder never cancels the registration or releases capacity. Participants respond through `PATCH /api/events/{event_id}/reconfirmation/me`; cancellation is separate.

## Errors and privacy

401 means missing/invalid/stale JWT; 403 means role or ownership failure; 404 means missing/inaccessible event or notification; 409 means the event is not eligible for reminders; 422 means invalid input. Inbox data never appears in the public or partner catalog. Verify current state before acting on a message.

See [Core setup and migrations](../../backend/README.md) and the runtime API schema. The mobile inbox is an in-app view, not an operating-system notification service.

from datetime import datetime
from enum import StrEnum

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Index, Integer, Float, String, Text, UniqueConstraint, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class EventStatus(StrEnum):
    DRAFT = "draft"
    PUBLISHED = "published"
    CANCELLED = "cancelled"


class EventFormat(StrEnum):
    IN_PERSON = "in_person"
    ONLINE = "online"


class RegistrationStatus(StrEnum):
    CONFIRMED = "confirmed"
    WAITLISTED = "waitlisted"
    CANCELLED = "cancelled"


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("role IN ('participant', 'organizer')", name="ck_users_role"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True, nullable=False)
    full_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(16), nullable=False, default="participant")
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.current_timestamp()
    )


class Event(Base):
    __tablename__ = "events"
    __table_args__ = (
        CheckConstraint("capacity > 0", name="ck_events_positive_capacity"),
        CheckConstraint(
            "status IN ('draft', 'published', 'cancelled')",
            name="ck_events_status",
        ),
        CheckConstraint(
            "event_format IS NULL OR event_format IN ('in_person', 'online')",
            name="ck_events_format",
        ),
        CheckConstraint("latitude IS NULL OR latitude BETWEEN -90 AND 90", name="ck_events_latitude"),
        CheckConstraint("longitude IS NULL OR longitude BETWEEN -180 AND 180", name="ck_events_longitude"),
        CheckConstraint("(latitude IS NULL) = (longitude IS NULL)", name="ck_events_coordinate_pair"),
        CheckConstraint("venue_type IS NULL OR venue_type IN ('indoor', 'outdoor', 'mixed', 'unknown')", name="ck_events_venue_type"),
        CheckConstraint("poster_focus_x BETWEEN 0 AND 1", name="ck_events_poster_focus_x"),
        CheckConstraint("poster_focus_y BETWEEN 0 AND 1", name="ck_events_poster_focus_y"),
        CheckConstraint("poster_zoom BETWEEN 1 AND 2", name="ck_events_poster_zoom"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    category: Mapped[str | None] = mapped_column(String(64), nullable=True)
    description: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    poster_file: Mapped[str | None] = mapped_column(String(80), nullable=True)
    poster_focus_x: Mapped[float] = mapped_column(Float, default=0.5, server_default="0.5", nullable=False)
    poster_focus_y: Mapped[float] = mapped_column(Float, default=0.5, server_default="0.5", nullable=False)
    poster_zoom: Mapped[float] = mapped_column(Float, default=1.0, server_default="1.0", nullable=False)
    registration_opens_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    registration_closes_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    cancellation_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    organizer_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    capacity: Mapped[int] = mapped_column(Integer)
    event_format: Mapped[str | None] = mapped_column(String(16), nullable=True)
    starts_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    ends_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    location: Mapped[str | None] = mapped_column(String(240), nullable=True)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    venue_type: Mapped[str | None] = mapped_column(String(16), nullable=True)
    courtslot_facility_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    waitlist_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    status: Mapped[str] = mapped_column(String(16), default=EventStatus.DRAFT.value)


class Registration(Base):
    __tablename__ = "registrations"
    __table_args__ = (
        CheckConstraint(
            "status IN ('confirmed', 'waitlisted', 'cancelled')",
            name="ck_registrations_status",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("events.id"))
    participant_id: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(
        String(16), default=RegistrationStatus.CONFIRMED.value
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.current_timestamp()
    )


Index(
    "uq_registrations_active_participant",
    Registration.event_id,
    Registration.participant_id,
    unique=True,
    sqlite_where=Registration.status.in_(
        (RegistrationStatus.CONFIRMED.value, RegistrationStatus.WAITLISTED.value)
    ),
)


class WaitlistOfferStatus(StrEnum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    EXPIRED = "expired"
    CANCELLED = "cancelled"


class WaitlistOffer(Base):
    __tablename__ = "waitlist_offers"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'accepted', 'expired', 'cancelled')",
            name="ck_waitlist_offers_status",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    registration_id: Mapped[int] = mapped_column(ForeignKey("registrations.id"))
    status: Mapped[str] = mapped_column(
        String(16), default=WaitlistOfferStatus.PENDING.value
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.current_timestamp()
    )


Index(
    "uq_waitlist_offers_pending_registration",
    WaitlistOffer.registration_id,
    unique=True,
    sqlite_where=WaitlistOffer.status == WaitlistOfferStatus.PENDING.value,
)


class AttendanceIntent(StrEnum):
    ATTENDING = "attending"
    NOT_ATTENDING = "not_attending"
    UNSURE = "unsure"


class Reconfirmation(Base):
    __tablename__ = "reconfirmations"
    __table_args__ = (
        CheckConstraint(
            "intent IN ('attending', 'not_attending', 'unsure')",
            name="ck_reconfirmations_intent",
        ),
        UniqueConstraint("registration_id", name="uq_reconfirmations_registration"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    registration_id: Mapped[int] = mapped_column(ForeignKey("registrations.id"))
    intent: Mapped[str] = mapped_column(String(16), nullable=False)
    responded_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class AttendanceRecord(Base):
    __tablename__ = "attendance_records"
    __table_args__ = (
        UniqueConstraint("event_id", "participant_id", name="uq_attendance_event_participant"),
        UniqueConstraint("registration_id", name="uq_attendance_registration"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("events.id"), nullable=False)
    registration_id: Mapped[int] = mapped_column(ForeignKey("registrations.id"), nullable=False)
    participant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    checked_in_by: Mapped[str] = mapped_column(String(64), nullable=False)
    checked_in_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class AuthRateLimit(Base):
    """Persistent fixed-window counters; the source address/email is never stored."""

    __tablename__ = "auth_rate_limits"
    __table_args__ = (
        CheckConstraint("hits > 0", name="ck_auth_rate_limits_positive_hits"),
    )

    scope: Mapped[str] = mapped_column(String(32), primary_key=True)
    identity_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    hits: Mapped[int] = mapped_column(Integer, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


Index("ix_auth_rate_limits_expires_at", AuthRateLimit.expires_at)


class Notification(Base):
    """Private in-app message, written atomically with the triggering event."""

    __tablename__ = "notifications"
    __table_args__ = (
        CheckConstraint(
            "kind IN ('registration_confirmed', 'registration_waitlisted', "
            "'seat_offer', 'offer_accepted', 'event_cancelled', "
            "'checked_in', 'reconfirmation_reminder', 'event_updated')",
            name="ck_notifications_kind",
        ),
        UniqueConstraint("dedupe_key", name="uq_notifications_dedupe_key"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    recipient_id: Mapped[str] = mapped_column(String(64), nullable=False)
    event_id: Mapped[int] = mapped_column(Integer, nullable=False)
    offer_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    kind: Mapped[str] = mapped_column(String(32), nullable=False)
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    message: Mapped[str] = mapped_column(String(500), nullable=False)
    dedupe_key: Mapped[str] = mapped_column(String(180), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.current_timestamp()
    )
    read_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


Index("ix_notifications_recipient_created", Notification.recipient_id, Notification.created_at)


class InterestQuestion(Base):
    """Optional immutable single-choice question configured on an event draft."""

    __tablename__ = "interest_questions"
    __table_args__ = (
        UniqueConstraint("event_id", "prompt", name="uq_interest_question_event_prompt"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("events.id"), nullable=False)
    prompt: Mapped[str] = mapped_column(String(240), nullable=False)
    options_json: Mapped[str] = mapped_column(Text, nullable=False)


class InterestResponse(Base):
    """One consented answer per registration/question; never exposed as a roster."""

    __tablename__ = "interest_responses"
    __table_args__ = (
        UniqueConstraint("registration_id", "question_id", name="uq_interest_response_registration_question"),
        CheckConstraint("consented = 1", name="ck_interest_response_consented"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    registration_id: Mapped[int] = mapped_column(ForeignKey("registrations.id"), nullable=False)
    question_id: Mapped[int] = mapped_column(ForeignKey("interest_questions.id"), nullable=False)
    answer: Mapped[str] = mapped_column(String(80), nullable=False)
    consented: Mapped[bool] = mapped_column(Boolean, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.current_timestamp())

"""SQLite-backed, atomic fixed-window limits for public authentication requests."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from math import ceil
from typing import Sequence

from sqlalchemy import delete
from sqlalchemy.orm import Session, sessionmaker

from app.domain.models import AuthRateLimit

# Explicit per-source limits. Reverse proxies must supply a trustworthy client IP.
LOGIN_IP_LIMIT = 30
LOGIN_IP_WINDOW = timedelta(minutes=10)
LOGIN_EMAIL_LIMIT = 10
LOGIN_EMAIL_WINDOW = timedelta(minutes=15)
REGISTER_IP_LIMIT = 10
REGISTER_IP_WINDOW = timedelta(minutes=30)


@dataclass(frozen=True)
class RateLimitRule:
    scope: str
    identity: str
    maximum: int
    window: timedelta


class RateLimitExceeded(Exception):
    def __init__(self, retry_after: int) -> None:
        self.retry_after = retry_after
        super().__init__("Too many authentication requests")


def consume_rate_limits(
    sessions: sessionmaker[Session],
    rules: Sequence[RateLimitRule],
    *,
    now: datetime | None = None,
) -> None:
    """Check and charge all counters in one SQLite write transaction.

    A blocked request charges none of its rules. Expired buckets are removed
    opportunistically to avoid indefinite retention of hashed identifiers.
    """
    value = now if now is not None else datetime.now(UTC)
    timestamp = value.astimezone(UTC).replace(tzinfo=None) if value.tzinfo else value
    pending: list[tuple[AuthRateLimit | None, RateLimitRule, str]] = []
    seen: set[tuple[str, str]] = set()
    for rule in rules:
        if (
            not rule.scope
            or len(rule.scope) > 32
            or not rule.identity
            or rule.maximum < 1
            or rule.window <= timedelta(0)
        ):
            raise ValueError("Invalid rate limit rule")
        key = (rule.scope, rule.identity)
        if key in seen:
            raise ValueError("Duplicate rate limit rule")
        seen.add(key)

    if not rules:
        return

    with sessions.begin() as session:
        session.connection().exec_driver_sql("BEGIN IMMEDIATE")
        session.execute(delete(AuthRateLimit).where(AuthRateLimit.expires_at <= timestamp))
        retry_after = 0
        for rule in rules:
            digest = sha256(
                f"LocalLoop\x00{rule.scope}\x00{rule.identity}".encode("utf-8")
            ).hexdigest()
            bucket = session.get(AuthRateLimit, (rule.scope, digest))
            if bucket is not None and bucket.hits >= rule.maximum:
                wait = ceil((bucket.expires_at - timestamp).total_seconds())
                retry_after = max(retry_after, wait, 1)
            pending.append((bucket, rule, digest))
        if retry_after:
            raise RateLimitExceeded(retry_after)

        for bucket, rule, digest in pending:
            if bucket is None:
                session.add(
                    AuthRateLimit(
                        scope=rule.scope,
                        identity_hash=digest,
                        hits=1,
                        expires_at=timestamp + rule.window,
                    )
                )
            else:
                bucket.hits += 1

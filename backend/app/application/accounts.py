from uuid import uuid4

from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError
from email_validator import EmailNotValidError, validate_email
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.domain.models import User
from app.infrastructure.auth import Principal, UserRole

PASSWORD_HASHER = PasswordHasher(
    time_cost=2, memory_cost=19456, parallelism=1, hash_len=32, salt_len=16, type=Type.ID
)
# A valid dummy hash gives unknown-account logins comparable verification cost.
UNKNOWN_ACCOUNT_HASH = '$argon2id$v=19$m=19456,t=2,p=1$fPJRMIJwqQg52BOl4kRfqQ$NL5OvTCmXcFszSMsiWip3rXDbD3IEEkI0Tfhrikbk9A'


class AccountAlreadyExists(Exception):
    pass


class InvalidCredentials(Exception):
    pass


def normalize_email(email: str) -> str:
    try:
        normalized = validate_email(email.strip(), check_deliverability=False).normalized
    except EmailNotValidError as exc:
        raise ValueError('Invalid email address') from exc
    normalized = normalized.casefold()
    if len(normalized) > 254:
        raise ValueError("Invalid email address")
    return normalized


def register_account(
    sessions: sessionmaker[Session], email: str, password: str,
    role: UserRole | str = UserRole.PARTICIPANT,
    full_name: str | None = None,
) -> User:
    """Create exactly one user role selected at signup, never a role upgrade."""
    return _create_account(sessions, email, password, UserRole(role), full_name=full_name)


def provision_organizer(
    sessions: sessionmaker[Session], email: str, password: str
) -> User:
    return _create_account(sessions, email, password, UserRole.ORGANIZER)


def _create_account(
    sessions: sessionmaker[Session], email: str, password: str, role: UserRole,
    full_name: str | None = None,
) -> User:
    normalized_email = normalize_email(email)
    if full_name is not None:
        full_name = full_name.strip()
        if not 1 <= len(full_name) <= 120:
            raise ValueError("Full name must contain 1 to 120 characters")
    if not 12 <= len(password) <= 128:
        raise ValueError('Password must contain between 12 and 128 characters')
    password_hash = PASSWORD_HASHER.hash(password)

    with sessions.begin() as session:
        session.connection().exec_driver_sql('BEGIN IMMEDIATE')
        if session.scalar(select(User.id).where(User.email == normalized_email)) is not None:
            raise AccountAlreadyExists('Account already exists')
        account = User(
            id=str(uuid4()),
            email=normalized_email,
            full_name=full_name,
            password_hash=password_hash,
            role=role.value,
        )
        session.add(account)
        session.flush()
        return account


def authenticate_account(
    sessions: sessionmaker[Session], email: str, password: str
) -> Principal:
    normalized_email = normalize_email(email)
    with sessions() as session:
        user = session.scalar(select(User).where(User.email == normalized_email))
        password_hash = user.password_hash if user is not None else UNKNOWN_ACCOUNT_HASH
        try:
            verified = PASSWORD_HASHER.verify(password_hash, password)
        except (VerificationError, InvalidHashError):
            verified = False
        if user is None or not verified:
            raise InvalidCredentials('Invalid email or password')
        return Principal(user_id=user.id, role=UserRole(user.role))

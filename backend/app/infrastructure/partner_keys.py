"""Separate server-side shared credentials for named catalog partners.

Keys authenticate the calling service. They never grant organizer/participant
permissions and are not embedded in Expo or returned by the API.
"""

from hmac import compare_digest
from os import getenv

PARTNER_KEY_ENV_VARS = {
    "aeriva": "LOCALLOOP_PARTNER_AERIVA_API_KEY",
    "courtslot": "LOCALLOOP_PARTNER_COURTSLOT_API_KEY",
}
MIN_PARTNER_KEY_BYTES = 32


class PartnerKeysUnavailable(Exception):
    """Missing, weak, or ambiguous partner credential configuration."""


class InvalidPartnerKey(Exception):
    """The supplied API key does not identify a configured partner."""


def authenticate_partner(api_key: str | None) -> str:
    """Authenticate one of two separately revocable partner credentials.

    Compare every configured key, regardless of whether the first one matches.
    Fail closed on weak/duplicate configuration instead of relying on a guess.
    """
    configured: list[tuple[str, str]] = []
    for partner, env_var in PARTNER_KEY_ENV_VARS.items():
        value = getenv(env_var)
        if value is None:
            continue
        if not value.isascii() or len(value.encode("utf-8")) < MIN_PARTNER_KEY_BYTES:
            raise PartnerKeysUnavailable("Partner API keys must be at least 32 bytes")
        configured.append((partner, value))

    if not configured or len({value for _, value in configured}) != len(configured):
        raise PartnerKeysUnavailable("Partner API key configuration is missing or ambiguous")

    # Do not let a JSON/query-string key, JWT, or malformed header act as a key.
    if not api_key or not api_key.isascii():
        raise InvalidPartnerKey("Missing partner credentials")

    matched: str | None = None
    for partner, configured_key in configured:
        if compare_digest(configured_key, api_key):
            matched = partner
    if matched is None:
        raise InvalidPartnerKey("Invalid partner credentials")
    return matched

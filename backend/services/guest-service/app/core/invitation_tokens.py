import base64
import hashlib
import hmac
import re
from uuid import UUID

from app.core.errors import ApiError
from app.core.settings import get_settings


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def keyring() -> list[bytes]:
    settings = get_settings()
    secrets = [settings.invitation_hmac_current_key, settings.invitation_hmac_previous_key]
    keys: list[bytes] = []
    for secret in secrets:
        if secret is None:
            continue
        value = secret.get_secret_value()
        if not re.fullmatch(r"[A-Za-z0-9_-]{43}", value):
            continue
        try:
            decoded = base64.urlsafe_b64decode(value + "=")
        except ValueError:
            continue
        if len(decoded) == 32 and decoded not in keys:
            keys.append(decoded)
    if not keys or settings.invitation_hmac_current_key is None:
        raise ApiError(503, "INVITATION_KEY_UNAVAILABLE", "Invitation links are not configured.")
    return keys


def derive_token(wedding_id: UUID, household_id: UUID, invitation_id: UUID, key: bytes | None = None) -> str:
    active_key = key or keyring()[0]
    message = b"coterieai:guest-invitation:v1\0" + wedding_id.bytes + household_id.bytes + invitation_id.bytes
    return base64.urlsafe_b64encode(hmac.digest(active_key, message, "sha256")).decode().rstrip("=")


def regenerate_token(wedding_id: UUID, household_id: UUID, invitation_id: UUID, stored_hash: str) -> str:
    matches = [
        candidate
        for key in keyring()
        if hmac.compare_digest(token_hash(candidate := derive_token(wedding_id, household_id, invitation_id, key)), stored_hash)
    ]
    if len(matches) != 1:
        raise ApiError(503, "INVITATION_KEY_UNAVAILABLE", "Invitation link material is unavailable.")
    return matches[0]

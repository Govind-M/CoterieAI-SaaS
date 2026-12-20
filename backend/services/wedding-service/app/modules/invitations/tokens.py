import base64
import hashlib
import hmac
import re
from datetime import datetime, timezone
from urllib.parse import urlsplit
from uuid import UUID

from app.core.settings import get_settings


TOKEN_PREFIX = "wi1"
TOKEN_PATTERN = re.compile(r"^wi1\.[A-Za-z0-9_-]{43}$")


def normalize_base64url_secret(value: str) -> bytes:
    if not re.fullmatch(r"[A-Za-z0-9_-]{43,128}", value):
        raise ValueError("Invitation derivation key is invalid.")

    padding = "=" * (-len(value) % 4)
    key = base64.urlsafe_b64decode(value + padding)

    if len(key) < 32:
        raise ValueError("Invitation derivation key must contain at least 32 bytes.")

    return key


def invitation_keyring() -> dict[str, bytes]:
    settings = get_settings()

    pairs = [
        (
            settings.invitation_key_id,
            settings.invitation_derivation_key,
        ),
        (
            settings.invitation_previous_key_id,
            settings.invitation_previous_derivation_key,
        ),
    ]

    keys: dict[str, bytes] = {}

    for key_id, secret in pairs:
        if key_id is None and secret is None:
            continue

        if not key_id or secret is None:
            raise ValueError("Invitation key configuration is incomplete.")

        if not re.fullmatch(r"[A-Za-z0-9_-]{1,32}", key_id):
            raise ValueError("Invitation key ID is invalid.")

        if key_id in keys:
            raise ValueError("Invitation key IDs must be unique.")

        keys[key_id] = normalize_base64url_secret(
            secret.get_secret_value()
        )

    if settings.invitation_key_id not in keys:
        raise ValueError("Active invitation key is unavailable.")

    return keys


def invitation_token_hash(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def invitation_expiry_microseconds(expires_at: datetime) -> int:
    if expires_at.tzinfo is None:
        raise ValueError("Invitation expiry must include a timezone.")

    utc_expiry = expires_at.astimezone(timezone.utc)
    epoch = datetime(1970, 1, 1, tzinfo=timezone.utc)
    duration = utc_expiry - epoch

    return (
        duration.days * 86_400_000_000
        + duration.seconds * 1_000_000
        + duration.microseconds
    )


def derive_invitation_token(
    operation_id: UUID,
    invitation_id: UUID,
    wedding_id: UUID,
    recipient_email: str,
    expires_at: datetime,
    key_id: str,
) -> str:
    keyring = invitation_keyring()

    if key_id not in keyring:
        raise ValueError("Invitation key is unavailable.")

    normalized_email = recipient_email.strip().lower()

    message = (
        b"coterieai.wedding.organiser-invitation.v1\0"
        + invitation_id.bytes
        + operation_id.bytes
        + wedding_id.bytes
        + hashlib.sha256(normalized_email.encode("utf-8")).digest()
        + invitation_expiry_microseconds(expires_at).to_bytes(
            8,
            "big",
        )
    )

    digest = hmac.digest(
        keyring[key_id],
        message,
        "sha256",
    )

    encoded = base64.urlsafe_b64encode(digest).decode("ascii")
    return f"{TOKEN_PREFIX}.{encoded.rstrip('=')}"


def validate_invitation_token_shape(raw_token: str) -> bool:
    return bool(TOKEN_PATTERN.fullmatch(raw_token))


def invitation_acceptance_url(raw_token: str) -> str:
    if not validate_invitation_token_shape(raw_token):
        raise ValueError("Invitation token is invalid.")

    frontend_origin = get_settings().frontend_origin.strip()
    parsed = urlsplit(frontend_origin)

    is_local_http = (
        parsed.scheme == "http"
        and parsed.hostname in {"localhost", "127.0.0.1"}
    )

    is_https = (
        parsed.scheme == "https"
        and parsed.hostname is not None
    )

    if not (is_local_http or is_https):
        raise ValueError(
            "Frontend origin must be HTTPS, except for local development."
        )

    if (
        parsed.username
        or parsed.password
        or parsed.path
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError("Frontend origin must not include a path or query.")

    return (
        f"{frontend_origin.rstrip('/')}"
        f"/#/organiser-invitations/accept"
        f"?token={raw_token}"
    )
import hashlib
import base64
import secrets
import hmac
import json

from datetime import datetime, timedelta, timezone
from uuid import UUID

import jwt

from app.config import get_settings

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError

password_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    return password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return password_hasher.verify(password_hash, password)
    except (VerifyMismatchError, InvalidHashError):
        return False
    

def generate_secure_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()



def generate_refresh_token() -> str:
    return secrets.token_urlsafe(48)


def generate_csrf_token() -> str:
    return secrets.token_urlsafe(32)


def get_jwt_secret() -> str:
    jwt_secret = get_settings().jwt_secret

    if jwt_secret is None:
        raise RuntimeError("JWT_SECRET is not configured.")

    return jwt_secret.get_secret_value()


def create_access_token(user_id: UUID) -> tuple[str, datetime]:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(minutes=settings.access_token_minutes)

    token = jwt.encode(
        {
            "iss": settings.jwt_issuer,
            "sub": str(user_id),
            "iat": int(now.timestamp()),
            "exp": int(expires_at.timestamp()),
        },
        get_jwt_secret(),
        algorithm="HS256",
    )

    return token, expires_at


def decode_access_token(token: str) -> dict:
    settings = get_settings()

    return jwt.decode(
        token,
        get_jwt_secret(),
        algorithms=["HS256"],
        issuer=settings.jwt_issuer,
        options={"require": ["exp", "sub", "iat"]},
    )
    
    


def derive_verification_token(
    token_id: UUID,
    user_id: UUID,
    snapshot: dict,
    key: str,
) -> str:
    padded_key = key + "=" * (-len(key) % 4)
    secret = base64.urlsafe_b64decode(padded_key.encode("utf-8"))

    if len(secret) != 32:
        raise ValueError("Invalid derivation key.")

    payload = json.dumps(
        {
            "purpose": "EMAIL_VERIFICATION",
            "token_id": str(token_id),
            "user_id": str(user_id),
            "snapshot": snapshot,
        },
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")

    digest = hmac.new(secret, payload, hashlib.sha256).digest()

    return base64.urlsafe_b64encode(digest).decode("utf-8").rstrip("=")
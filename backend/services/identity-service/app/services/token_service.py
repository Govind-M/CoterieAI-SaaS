from datetime import datetime, timedelta, timezone
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import EmailVerificationToken, User
from app.security import derive_verification_token, hash_token


def create_verification_token(
    db: Session,
    user_id,
) -> tuple[EmailVerificationToken, str]:
    settings = get_settings()

    if not settings.email_derivation_key_id or not settings.email_derivation_key:
        raise RuntimeError("Email derivation key is not configured.")

    user = db.get(User, user_id)

    if user is None:
        raise ValueError("User not found.")

    now = datetime.now(timezone.utc)

    active_tokens = db.scalars(
        select(EmailVerificationToken).where(
            EmailVerificationToken.user_id == user.id,
            EmailVerificationToken.used_at.is_(None),
            EmailVerificationToken.revoked_at.is_(None),
        )
    ).all()

    for active_token in active_tokens:
        active_token.revoked_at = now

    token_id = uuid4()

    snapshot = {
        "recipient_email": user.email,
        "full_name": user.full_name,
    }

    raw_token = derive_verification_token(
        token_id=token_id,
        user_id=user.id,
        snapshot=snapshot,
        key=settings.email_derivation_key.get_secret_value(),
    )

    token = EmailVerificationToken(
        id=token_id,
        user_id=user.id,
        token_hash=hash_token(raw_token),
        key_id=settings.email_derivation_key_id,
        delivery_snapshot=snapshot,
        expires_at=now + timedelta(hours=settings.email_verification_hours),
    )

    db.add(token)
    db.flush()

    return token, raw_token


def verify_email_token(
    db: Session,
    raw_token: str,
) -> User | None:
    now = datetime.now(timezone.utc)

    token = db.scalar(
        select(EmailVerificationToken).where(
            EmailVerificationToken.token_hash == hash_token(raw_token),
            EmailVerificationToken.used_at.is_(None),
            EmailVerificationToken.revoked_at.is_(None),
        )
    )

    if token is None:
        return None

    if token.expires_at <= now:
        return None

    user = db.get(User, token.user_id)

    if user is None:
        return None

    token.used_at = now
    user.is_email_verified = True

    db.commit()

    return user
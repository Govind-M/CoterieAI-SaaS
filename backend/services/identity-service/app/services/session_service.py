from datetime import datetime, timedelta, timezone
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import RefreshSession, User
from app.schemas import LoginRequest
from app.security import (
    generate_csrf_token,
    generate_refresh_token,
    hash_password,
    hash_token,
    verify_password,
)


class AuthenticationError(Exception):
    def __init__(self, status_code: int, code: str, message: str):
        self.status_code = status_code
        self.code = code
        self.message = message


def create_refresh_session(
    database: Session,
    user_id: UUID,
) -> tuple[RefreshSession, str, str]:
    settings = get_settings()
    raw_token = generate_refresh_token()

    session = RefreshSession(
        user_id=user_id,
        token_hash=hash_token(raw_token),
        expires_at=datetime.now(timezone.utc)
        + timedelta(days=settings.refresh_token_days),
    )

    database.add(session)
    database.flush()

    return session, raw_token, generate_csrf_token()


def authenticate(
    database: Session,
    data: LoginRequest,
) -> tuple[User, RefreshSession, str, str]:
    user = database.scalar(
        select(User).where(User.email == data.email)
    )

    if user is None:
        verify_password(data.password, hash_password("timing-equaliser"))
        raise AuthenticationError(
            401,
            "INVALID_CREDENTIALS",
            "Email or password is incorrect.",
        )

    if not verify_password(data.password, user.password_hash):
        raise AuthenticationError(
            401,
            "INVALID_CREDENTIALS",
            "Email or password is incorrect.",
        )

    if user.account_status == "SUSPENDED":
        raise AuthenticationError(
            403,
            "ACCOUNT_SUSPENDED",
            "This account is suspended.",
        )

    if user.account_status == "DELETED":
        raise AuthenticationError(
            403,
            "ACCOUNT_DELETED",
            "This account has been deleted.",
        )

    if not user.is_email_verified:
        raise AuthenticationError(
            403,
            "EMAIL_NOT_VERIFIED",
            "Verify your email address before logging in.",
        )

    session, refresh_token, csrf_token = create_refresh_session(
        database,
        user.id,
    )

    database.commit()

    return user, session, refresh_token, csrf_token


def revoke_all_active_sessions(
    database: Session,
    user_id: UUID,
) -> int:
    now = datetime.now(timezone.utc)

    sessions = database.scalars(
        select(RefreshSession).where(
            RefreshSession.user_id == user_id,
            RefreshSession.used_at.is_(None),
            RefreshSession.revoked_at.is_(None),
            RefreshSession.expires_at > now,
        )
    ).all()

    for session in sessions:
        session.revoked_at = now

    return len(sessions)


def rotate_refresh_session(
    database: Session,
    raw_token: str,
) -> tuple[User, RefreshSession, str, str]:
    session = database.scalar(
        select(RefreshSession)
        .where(RefreshSession.token_hash == hash_token(raw_token))
        .with_for_update()
    )

    if session is None:
        raise AuthenticationError(
            401,
            "INVALID_REFRESH_TOKEN",
            "Refresh session not recognised; log in again.",
        )

    if session.used_at is not None or session.revoked_at is not None:
        revoke_all_active_sessions(database, session.user_id)
        database.commit()
        raise AuthenticationError(
            401,
            "REFRESH_TOKEN_REUSE",
            "Refresh session was already used or revoked; log in again.",
        )

    if session.expires_at <= datetime.now(timezone.utc):
        raise AuthenticationError(
            401,
            "REFRESH_TOKEN_EXPIRED",
            "Refresh session expired; log in again.",
        )

    user = database.get(User, session.user_id)

    if user is None or user.account_status != "ACTIVE":
        raise AuthenticationError(
            401,
            "INVALID_REFRESH_TOKEN",
            "Refresh session not recognised; log in again.",
        )

    session.used_at = datetime.now(timezone.utc)

    new_session, new_refresh_token, csrf_token = create_refresh_session(
        database,
        user.id,
    )

    database.commit()

    return user, new_session, new_refresh_token, csrf_token
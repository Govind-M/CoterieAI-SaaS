from sqlalchemy import select
from sqlalchemy.orm import Session

from app.integrations.notification_client import enqueue_verification_email
from app.models import User
from app.schemas import RegisterRequest
from app.security import hash_password
from app.services.token_service import create_verification_token


def register_user(
    db: Session,
    data: RegisterRequest,
) -> tuple[User, str]:
    email = str(data.email).lower()

    existing_user = db.scalar(
        select(User).where(User.email == email)
    )

    if existing_user is not None:
        raise ValueError("An account with this email already exists.")

    user = User(
        full_name=data.full_name,
        email=email,
        password_hash=hash_password(data.password),
        account_status="ACTIVE",
        is_email_verified=False,
    )

    db.add(user)
    db.flush()

    verification_token, raw_token = create_verification_token(
        db,
        user.id,
    )

    db.commit()
    db.refresh(user)

    enqueue_verification_email(
        recipient_email=user.email,
        user_id=user.id,
        operation_id=verification_token.id,
    )

    return user, raw_token


def resend_verification(
    db: Session,
    email: str,
) -> tuple[User, str] | None:
    user = db.scalar(
        select(User).where(User.email == email.lower())
    )

    if (
        user is None
        or user.is_email_verified
        or user.account_status != "ACTIVE"
    ):
        return None

    verification_token, raw_token = create_verification_token(
        db,
        user.id,
    )

    db.commit()
    db.refresh(user)

    enqueue_verification_email(
        recipient_email=user.email,
        user_id=user.id,
        operation_id=verification_token.id,
    )

    return user, raw_token
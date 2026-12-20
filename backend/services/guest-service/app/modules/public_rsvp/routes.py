import re
from typing import Annotated

from fastapi import APIRouter, Depends, Header
from sqlalchemy.orm import Session

from app.core.errors import ApiError, success
from app.database.session import get_db
from app.modules.public_rsvp.schemas import RsvpSubmission
from app.modules.public_rsvp.service import public_invitation, submit_rsvp


router = APIRouter(prefix="/api/v1/guest-invitations", tags=["Public guest invitations"])


def idempotency_key(value: str | None = Header(default=None, alias="Idempotency-Key")) -> str:
    if value is None or not re.fullmatch(r"[!-~]{1,200}", value):
        raise ApiError(422, "INVALID_IDEMPOTENCY_KEY", "A printable Idempotency-Key is required.")
    return value


Key = Annotated[str, Depends(idempotency_key)]


@router.get("/{token}")
def get_public_invitation(token: str, db: Session = Depends(get_db)) -> dict:
    return success(public_invitation(db, token), "Guest invitation retrieved successfully.")


@router.post("/{token}/rsvp")
def submit_public_rsvp(token: str, data: RsvpSubmission, key: Key, db: Session = Depends(get_db)) -> dict:
    return success(submit_rsvp(db, token, data, key), "RSVP recorded successfully.")

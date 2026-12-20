import re
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header
from sqlalchemy.orm import Session

from app.core.errors import ApiError, success
from app.database.session import get_db
from app.dependencies import GuestsManage
from app.modules.guest_invitations.service import issue_invitation, revoke_invitation


router = APIRouter(prefix="/api/v1/weddings/{wedding_id}/guests/{household_id}/invitation", tags=["Guest invitations"])


def require_idempotency_key(value: str | None = Header(default=None, alias="Idempotency-Key")) -> str:
    if value is None or not re.fullmatch(r"[!-~]{1,200}", value):
        raise ApiError(422, "INVALID_IDEMPOTENCY_KEY", "A printable Idempotency-Key is required.")
    return value


IdempotencyKey = Annotated[str, Depends(require_idempotency_key)]


@router.post("")
def create_invitation(wedding_id: UUID, household_id: UUID, current_user: GuestsManage, key: IdempotencyKey, db: Session = Depends(get_db)) -> dict:
    return success(issue_invitation(db, wedding_id, household_id, current_user.user_id, key, resend=False), "Guest invitation created successfully.")


@router.post("/resend")
def resend_invitation(wedding_id: UUID, household_id: UUID, current_user: GuestsManage, key: IdempotencyKey, db: Session = Depends(get_db)) -> dict:
    return success(issue_invitation(db, wedding_id, household_id, current_user.user_id, key, resend=True), "Guest invitation resent successfully.")


@router.delete("")
def revoke_invitation_route(wedding_id: UUID, household_id: UUID, _: GuestsManage, db: Session = Depends(get_db)) -> dict:
    return success(revoke_invitation(db, wedding_id, household_id), "Guest invitation revoked successfully.")

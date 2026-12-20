import hashlib
import hmac
import re
from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.core.invitation_tokens import regenerate_token
from app.core.settings import get_settings
from app.database.session import get_db
from app.models import GuestHousehold, GuestInvitationToken, IdempotencyRecord
from app.modules.guest_invitations.service import INVITATION_OPERATIONS, invitation_url
from app.core.wedding_authorization import get_guest_invitation_context


router = APIRouter()


class GuestInvitationMaterialRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    template_key: str
    operation_id: UUID
    invitation_id: UUID
    wedding_id: UUID
    household_id: UUID
    recipient_email: str = Field(min_length=3, max_length=255)
    job_key: str = Field(min_length=1, max_length=200)


def is_local(request: Request) -> bool:
    return (request.client.host if request.client else "") in {"127.0.0.1", "::1", "localhost"}


def validate_request(request: Request) -> None:
    settings = get_settings()
    local_http = settings.environment.lower() == "development" and settings.allow_insecure_local_material_calls and request.url.scheme == "http" and is_local(request)
    if not settings.invitation_material_enabled:
        raise HTTPException(503, "Guest invitation material is unavailable.")
    if request.url.scheme != "https" and not local_http:
        raise HTTPException(403, "HTTPS is required.")
    hashes = [value.get_secret_value() for value in (settings.invitation_material_token_sha256, settings.invitation_material_previous_token_sha256) if value]
    scheme, _, token = request.headers.get("Authorization", "").partition(" ")
    if not hashes:
        raise HTTPException(503, "Guest invitation material is unavailable.")
    if scheme.lower() != "bearer" or not re.fullmatch(r"[!-~]{43,512}", token):
        raise HTTPException(401, "Unauthorized.")
    actual = hashlib.sha256(token.encode()).hexdigest()
    if not any(hmac.compare_digest(actual, value) for value in hashes):
        raise HTTPException(401, "Unauthorized.")


def not_found() -> HTTPException:
    return HTTPException(404, "Guest invitation material is no longer eligible.")


@router.post("/internal/v1/guest-invitation-material", include_in_schema=False)
def get_guest_invitation_material(data: GuestInvitationMaterialRequest, request: Request, db: Session = Depends(get_db)) -> dict:
    validate_request(request)
    valid_invitation = data.template_key == "GUEST_INVITATION" and data.job_key == f"guest:invitation:v1:{data.operation_id}"
    valid_confirmation = data.template_key == "RSVP_CONFIRMATION" and data.job_key == f"guest:rsvp-confirmation:v1:{data.operation_id}"
    if not valid_invitation and not valid_confirmation:
        raise not_found()
    record = db.get(IdempotencyRecord, data.operation_id)
    allowed_operations = INVITATION_OPERATIONS if valid_invitation else {"GUEST_RSVP_SUBMIT"}
    if record is None or record.operation not in allowed_operations or record.notification_state != "ENQUEUED":
        raise not_found()
    snapshot = record.response_payload
    if snapshot.get("invitation_id") != str(data.invitation_id) or snapshot.get("wedding_id") != str(data.wedding_id) or snapshot.get("household_id") != str(data.household_id) or snapshot.get("recipient_email") != data.recipient_email:
        raise not_found()
    token = db.get(GuestInvitationToken, data.invitation_id)
    household = db.get(GuestHousehold, data.household_id)
    if token is None or household is None or household.deleted_at is not None or token.wedding_id != data.wedding_id or token.household_id != data.household_id:
        raise not_found()
    context = get_guest_invitation_context(token.wedding_id)
    if valid_confirmation:
        if snapshot.get("response_status") not in {"ACCEPTED", "DECLINED"} or not isinstance(snapshot.get("attendee_count"), int) or not isinstance(snapshot.get("responded_at"), str):
            raise not_found()
        return {
            "template_key": "RSVP_CONFIRMATION",
            "recipient_email": data.recipient_email,
            "contact_name": snapshot["contact_name"],
            "wedding_title": context["wedding_title"],
            "response_status": snapshot["response_status"],
            "attendee_count": snapshot["attendee_count"],
            "responded_at": snapshot["responded_at"],
        }
    if token.revoked_at is not None or token.expires_at <= datetime.now(timezone.utc):
        raise not_found()
    raw = regenerate_token(token.wedding_id, token.household_id, token.id, token.token_hash)
    return {
        "template_key": "GUEST_INVITATION",
        "operation_id": str(record.id),
        "invitation_id": str(token.id),
        "wedding_id": str(token.wedding_id),
        "household_id": str(household.id),
        "recipient_email": data.recipient_email,
        "contact_name": household.contact_name,
        "wedding_title": context["wedding_title"],
        "expires_at": token.expires_at.isoformat(),
        "action_url": invitation_url(raw),
    }

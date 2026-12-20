import hashlib
import json
import re
from datetime import datetime, timedelta, timezone
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.core.invitation_tokens import token_hash
from app.core.planning_events import rsvp_event_details
from app.core.settings import get_settings
from app.core.wedding_authorization import get_guest_invitation_context
from app.models import GuestHousehold, GuestInvitationToken, HouseholdEventInvitation, IdempotencyRecord, RsvpResponse
from app.modules.public_rsvp.schemas import RsvpSubmission


RSVP_OPERATION = "GUEST_RSVP_SUBMIT"


def invitation_not_found() -> ApiError:
    return ApiError(404, "INVITATION_NOT_FOUND", "Invitation not found.")


def validate_token(raw_token: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9_-]{43}", raw_token):
        raise invitation_not_found()
    return token_hash(raw_token)


def token_state(db: Session, token_digest: str, *, lock: bool = False) -> tuple[GuestInvitationToken, GuestHousehold, list[UUID]]:
    query = select(GuestInvitationToken).where(GuestInvitationToken.token_hash == token_digest)
    if lock:
        query = query.with_for_update()
    token = db.scalar(query)
    if token is None:
        raise invitation_not_found()
    household_query = select(GuestHousehold).where(
        GuestHousehold.id == token.household_id,
        GuestHousehold.wedding_id == token.wedding_id,
    )
    if lock:
        household_query = household_query.with_for_update()
    household = db.scalar(household_query)
    if household is None or household.deleted_at is not None or token.revoked_at is not None or token.expires_at <= datetime.now(timezone.utc):
        raise invitation_not_found()
    events = list(db.scalars(select(HouseholdEventInvitation.event_id).where(
        HouseholdEventInvitation.wedding_id == token.wedding_id,
        HouseholdEventInvitation.household_id == household.id,
    ).order_by(HouseholdEventInvitation.event_id)).all())
    return token, household, events


def trusted_context(wedding_id: UUID, event_ids: list[UUID], *, require_open: bool = False) -> tuple[dict, list[dict]]:
    settings = get_settings()
    if not settings.public_rsvp_enabled:
        raise ApiError(503, "PUBLIC_RSVP_UNAVAILABLE", "Public RSVP is not available yet.")
    wedding = get_guest_invitation_context(wedding_id)
    if require_open and not wedding["rsvp_submissions_open"]:
        raise ApiError(409, "RSVP_CLOSED", "RSVP submissions are closed.")
    return wedding, rsvp_event_details(wedding_id, event_ids)


def serialize_rsvp(response: RsvpResponse | None) -> dict | None:
    if response is None or response.response_status == "PENDING":
        return None
    return {
        "response_status": response.response_status,
        "attendee_count": response.attendee_count,
        "responded_at": response.responded_at.isoformat() if response.responded_at else None,
    }


def public_invitation(db: Session, raw_token: str) -> dict:
    token, household, event_ids = token_state(db, validate_token(raw_token))
    wedding_id = token.wedding_id
    household_id = household.id
    db.rollback()
    wedding, events = trusted_context(wedding_id, event_ids)
    response = db.scalar(select(RsvpResponse).where(
        RsvpResponse.wedding_id == wedding_id,
        RsvpResponse.household_id == household_id,
    ))
    return {
        "wedding": {
            "bride_name": wedding["bride_name"],
            "groom_name": wedding["groom_name"],
            "title": wedding["wedding_title"],
            "welcome_message": wedding["welcome_message"],
            "timezone": wedding["timezone"],
        },
        "household": {
            "contact_name": household.contact_name,
            "permitted_attendees": household.permitted_attendee_count,
        },
        "events": events,
        "rsvp": serialize_rsvp(response),
        "expires_at": token.expires_at.isoformat(),
        "rsvp_submissions_open": wedding["rsvp_submissions_open"],
    }


def request_fingerprint(token: GuestInvitationToken, data: RsvpSubmission) -> str:
    payload = {
        "operation": RSVP_OPERATION,
        "invitation_id": str(token.id),
        "wedding_id": str(token.wedding_id),
        "household_id": str(token.household_id),
        **data.model_dump(),
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def submit_rsvp(db: Session, raw_token: str, data: RsvpSubmission, idempotency_key: str) -> dict:
    token_digest = validate_token(raw_token)
    initial_token, _, initial_events = token_state(db, token_digest)
    wedding_id = initial_token.wedding_id
    db.rollback()
    wedding, _ = trusted_context(wedding_id, initial_events, require_open=True)

    token, household, current_events = token_state(db, token_digest, lock=True)
    if current_events != initial_events:
        raise ApiError(409, "INVITATION_CHANGED", "The invitation changed. Please retry your RSVP.")
    now = datetime.now(timezone.utc)
    fingerprint = request_fingerprint(token, data)
    existing = db.scalar(select(IdempotencyRecord).where(
        IdempotencyRecord.requested_by_user_id == token.id,
        IdempotencyRecord.operation == RSVP_OPERATION,
        IdempotencyRecord.idempotency_key == idempotency_key,
    ).with_for_update())
    if existing is not None:
        if existing.request_hash != fingerprint:
            raise ApiError(409, "IDEMPOTENCY_CONFLICT", "This Idempotency-Key was used with another RSVP.")
        if existing.expires_at > now:
            return dict(existing.response_payload)
        db.delete(existing)
        db.flush()

    if data.attendee_count > household.permitted_attendee_count:
        raise ApiError(422, "ATTENDEE_LIMIT_EXCEEDED", "Attendee count exceeds the invitation limit.")
    response = db.scalar(select(RsvpResponse).where(
        RsvpResponse.wedding_id == token.wedding_id,
        RsvpResponse.household_id == household.id,
    ).with_for_update())
    if response is None:
        response = RsvpResponse(wedding_id=token.wedding_id, household_id=household.id)
        db.add(response)
    response.response_status = data.response_status
    response.attendee_count = data.attendee_count
    response.responded_at = now
    notification_state = "PENDING" if household.email and get_settings().invitation_delivery_enabled else None
    result = {
        "household_id": str(household.id),
        "response_status": response.response_status,
        "attendee_count": response.attendee_count,
        "responded_at": now.isoformat(),
        "notification_state": notification_state,
    }
    db.add(IdempotencyRecord(
        wedding_id=token.wedding_id,
        household_id=household.id,
        requested_by_user_id=token.id,
        operation=RSVP_OPERATION,
        idempotency_key=idempotency_key,
        request_hash=fingerprint,
        response_payload={
            **result,
            "invitation_id": str(token.id),
            "recipient_email": household.email,
            "contact_name": household.contact_name,
            "wedding_title": wedding["wedding_title"],
        },
        notification_state=notification_state,
        expires_at=now + timedelta(hours=24),
    ))
    db.commit()
    return result

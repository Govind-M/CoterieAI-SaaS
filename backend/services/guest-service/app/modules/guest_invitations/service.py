import hashlib
import json
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.core.invitation_tokens import derive_token, regenerate_token, token_hash
from app.core.planning_events import invitation_event_starts
from app.core.settings import get_settings
from app.models import GuestInvitationToken, HouseholdEventInvitation, IdempotencyRecord
from app.modules.guests.repository import get_household


CREATE_OPERATION = "GUEST_INVITATION_CREATE"
RESEND_OPERATION = "GUEST_INVITATION_RESEND"
INVITATION_OPERATIONS = {CREATE_OPERATION, RESEND_OPERATION}


def invitation_url(raw_token: str) -> str:
    return f"{get_settings().frontend_origin.rstrip('/')}/#/guest-invitations/{raw_token}"


def event_ids(db: Session, wedding_id: UUID, household_id: UUID) -> list[UUID]:
    return list(db.scalars(select(HouseholdEventInvitation.event_id).where(
        HouseholdEventInvitation.wedding_id == wedding_id,
        HouseholdEventInvitation.household_id == household_id,
    )).all())


def expiry_for(starts: list[datetime], now: datetime) -> datetime:
    default_expiry = now + timedelta(days=30)
    dated = [value.astimezone(timezone.utc) for value in starts]
    if not dated:
        return default_expiry
    latest = max(dated)
    buffered = min(default_expiry, latest - timedelta(days=5))
    expiry = buffered if buffered - now >= timedelta(hours=24) else latest
    if expiry <= now:
        raise ApiError(409, "INVITATION_WINDOW_CLOSED", "The invitation window has already closed.")
    return expiry


def active_token(db: Session, wedding_id: UUID, household_id: UUID, lock: bool = False) -> GuestInvitationToken | None:
    statement = select(GuestInvitationToken).where(
        GuestInvitationToken.wedding_id == wedding_id,
        GuestInvitationToken.household_id == household_id,
        GuestInvitationToken.revoked_at.is_(None),
    )
    if lock:
        statement = statement.with_for_update()
    return db.scalar(statement)


def invitation_summary(db: Session, wedding_id: UUID, household_id: UUID) -> dict | None:
    token = active_token(db, wedding_id, household_id)
    if token is None:
        return None
    record = db.scalar(select(IdempotencyRecord).where(
        IdempotencyRecord.wedding_id == wedding_id,
        IdempotencyRecord.household_id == household_id,
        IdempotencyRecord.response_payload["invitation_id"].astext == str(token.id),
    ).order_by(IdempotencyRecord.created_at.desc()))
    status = "EXPIRED" if token.expires_at <= datetime.now(timezone.utc) else "ACTIVE"
    return {
        "id": str(token.id),
        "status": status,
        "expires_at": token.expires_at.isoformat(),
        "created_at": token.created_at.isoformat(),
        "notification_state": record.notification_state if record else None,
        "delivery_attempts": record.delivery_attempts if record else 0,
        "last_delivery_error_code": record.last_delivery_error_code if record else None,
    }


def _fingerprint(wedding_id: UUID, household_id: UUID, operation: str) -> str:
    return hashlib.sha256(json.dumps([str(wedding_id), str(household_id), operation], separators=(",", ":")).encode()).hexdigest()


def issue_invitation(db: Session, wedding_id: UUID, household_id: UUID, user_id: UUID, idempotency_key: str, *, resend: bool) -> dict:
    settings = get_settings()
    if not settings.invitation_enabled:
        raise ApiError(503, "INVITATION_HANDOFF_UNAVAILABLE", "Guest invitations are disabled.")
    operation = RESEND_OPERATION if resend else CREATE_OPERATION
    fingerprint = _fingerprint(wedding_id, household_id, operation)
    now = datetime.now(timezone.utc)
    existing = db.scalar(select(IdempotencyRecord).where(
        IdempotencyRecord.requested_by_user_id == user_id,
        IdempotencyRecord.operation == operation,
        IdempotencyRecord.idempotency_key == idempotency_key,
    ).with_for_update())
    if existing:
        if existing.request_hash != fingerprint:
            raise ApiError(409, "IDEMPOTENCY_CONFLICT", "This idempotency key was used for another invitation request.")
        if existing.expires_at <= now:
            raise ApiError(409, "IDEMPOTENCY_EXPIRED", "Use a new idempotency key for this invitation request.")
        response = dict(existing.response_payload)
        token = db.get(GuestInvitationToken, UUID(response["invitation_id"]))
        if token is None:
            raise ApiError(503, "INVITATION_RECOVERY_REQUIRED", "Invitation delivery metadata is unavailable.")
        response["invitation_url"] = invitation_url(regenerate_token(token.wedding_id, token.household_id, token.id, token.token_hash))
        return response

    household = get_household(db, wedding_id, household_id, for_update=True)
    if household is None:
        raise ApiError(404, "GUEST_NOT_FOUND", "Guest household was not found.")
    current = active_token(db, wedding_id, household_id, lock=True)
    if current and current.expires_at <= now:
        current.revoked_at = now
        current = None
    if current and not resend:
        raise ApiError(409, "INVITATION_EXISTS", "An active invitation already exists for this household.")
    if resend and current is None:
        raise ApiError(404, "INVITATION_NOT_FOUND", "There is no active invitation to resend.")

    starts = invitation_event_starts(wedding_id, event_ids(db, wedding_id, household_id))
    expires_at = expiry_for(starts, now)
    if current:
        current.revoked_at = now

    invitation_id = uuid4()
    raw_token = derive_token(wedding_id, household_id, invitation_id)
    token = GuestInvitationToken(id=invitation_id, wedding_id=wedding_id, household_id=household_id, token_hash=token_hash(raw_token), expires_at=expires_at)
    db.add(token)
    state = "PENDING" if household.email and settings.invitation_delivery_enabled else None
    response = {"invitation_id": str(invitation_id), "wedding_id": str(wedding_id), "household_id": str(household_id), "contact_name": household.contact_name, "recipient_email": household.email, "expires_at": expires_at.isoformat(), "notification_state": state, "invitation_url": invitation_url(raw_token)}
    db.add(IdempotencyRecord(wedding_id=wedding_id, household_id=household_id, requested_by_user_id=user_id, operation=operation, idempotency_key=idempotency_key, request_hash=fingerprint, response_payload={key: value for key, value in response.items() if key != "invitation_url"}, notification_state=state, expires_at=expires_at + timedelta(hours=24)))
    db.commit()
    return response


def revoke_invitation(db: Session, wedding_id: UUID, household_id: UUID) -> dict:
    household = get_household(db, wedding_id, household_id, for_update=True)
    if household is None:
        raise ApiError(404, "GUEST_NOT_FOUND", "Guest household was not found.")
    token = active_token(db, wedding_id, household_id, lock=True)
    if token is None:
        raise ApiError(404, "INVITATION_NOT_FOUND", "There is no active invitation to revoke.")
    token.revoked_at = datetime.now(timezone.utc)
    records = db.scalars(select(IdempotencyRecord).where(IdempotencyRecord.wedding_id == wedding_id, IdempotencyRecord.household_id == household_id, IdempotencyRecord.operation.in_(INVITATION_OPERATIONS), IdempotencyRecord.notification_state == "PENDING").with_for_update()).all()
    for record in records:
        record.notification_state = "CANCELLED"
    db.commit()
    return {"household_id": str(household_id), "revoked": True}

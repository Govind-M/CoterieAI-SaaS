from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.core.planning_events import validate_guest_events
from app.models import GuestHousehold, GuestInvitationToken, IdempotencyRecord
from app.modules.guest_invitations.service import INVITATION_OPERATIONS
from app.modules.guests import repository
from app.modules.guests.schemas import CreateGuestRequest, ReplaceGuestEventsRequest, UpdateGuestRequest


def create_guest(db: Session, wedding_id: UUID, user_id: UUID, data: CreateGuestRequest) -> dict:
    validate_guest_events(wedding_id, data.invited_event_ids)
    values = data.model_dump(by_alias=False, exclude={"invited_event_ids"})
    household = GuestHousehold(
        wedding_id=wedding_id,
        created_by_user_id=user_id,
        **values,
    )
    db.add(household)
    db.flush()
    repository.replace_event_invitations(db, household, data.invited_event_ids)
    db.commit()
    db.refresh(household)
    return repository.household_view(db, household)


def get_guest(db: Session, wedding_id: UUID, household_id: UUID, include_deleted: bool = False) -> dict:
    household = repository.get_household(
        db,
        wedding_id,
        household_id,
        include_deleted=include_deleted,
    )
    if household is None:
        raise ApiError(404, "GUEST_NOT_FOUND", "Guest household was not found.")
    return repository.household_view(db, household)


def list_guests(db: Session, wedding_id: UUID, **filters) -> tuple[list[dict], int]:
    households, total = repository.list_households(db, wedding_id, **filters)
    return [repository.household_view(db, household) for household in households], total


def update_guest(db: Session, wedding_id: UUID, household_id: UUID, data: UpdateGuestRequest) -> dict:
    household = repository.get_household(db, wedding_id, household_id, for_update=True)
    if household is None:
        raise ApiError(404, "GUEST_NOT_FOUND", "Guest household was not found.")

    values = data.model_dump(exclude_unset=True, by_alias=False)
    next_email = values.get("email", household.email)
    next_phone = values.get("phone_number", household.phone_number)
    if not next_email and not next_phone:
        raise ApiError(422, "CONTACT_REQUIRED", "A guest household needs an email address or phone number.")

    permitted = values.get("permitted_attendee_count")
    if permitted is not None:
        accepted = repository.accepted_rsvp_for_update(db, wedding_id, household_id)
        if accepted and accepted.attendee_count and permitted < accepted.attendee_count:
            raise ApiError(
                409,
                "ATTENDEE_LIMIT_CONFLICT",
                "The attendee limit cannot be lower than the accepted RSVP count.",
            )

    for field, value in values.items():
        setattr(household, field, value)
    db.commit()
    db.refresh(household)
    return repository.household_view(db, household)


def replace_guest_events(
    db: Session,
    wedding_id: UUID,
    household_id: UUID,
    data: ReplaceGuestEventsRequest,
) -> dict:
    validate_guest_events(wedding_id, data.invited_event_ids)
    household = repository.get_household(db, wedding_id, household_id, for_update=True)
    if household is None:
        raise ApiError(404, "GUEST_NOT_FOUND", "Guest household was not found.")
    repository.replace_event_invitations(db, household, data.invited_event_ids)
    db.commit()
    db.refresh(household)
    return repository.household_view(db, household)


def delete_guest(db: Session, wedding_id: UUID, household_id: UUID) -> dict:
    household = repository.get_household(db, wedding_id, household_id, for_update=True)
    if household is None:
        raise ApiError(404, "GUEST_NOT_FOUND", "Guest household was not found.")
    now = datetime.now(timezone.utc)
    for token in db.query(GuestInvitationToken).filter(
        GuestInvitationToken.wedding_id == wedding_id,
        GuestInvitationToken.household_id == household_id,
        GuestInvitationToken.revoked_at.is_(None),
    ):
        token.revoked_at = now
    for record in db.query(IdempotencyRecord).filter(
        IdempotencyRecord.wedding_id == wedding_id,
        IdempotencyRecord.household_id == household_id,
        IdempotencyRecord.operation.in_(INVITATION_OPERATIONS),
        IdempotencyRecord.notification_state == "PENDING",
    ):
        record.notification_state = "CANCELLED"
    repository.soft_delete_household(household)
    db.commit()
    return {"id": str(household_id), "deleted": True}

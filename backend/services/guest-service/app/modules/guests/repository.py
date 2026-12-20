from collections.abc import Sequence
from datetime import datetime
from uuid import UUID

from sqlalchemy import Select, and_, func, or_, select
from sqlalchemy.orm import Session

from app.models import GuestHousehold, HouseholdEventInvitation, RsvpResponse


def active_household_statement(wedding_id: UUID, household_id: UUID) -> Select[tuple[GuestHousehold]]:
    return select(GuestHousehold).where(
        GuestHousehold.wedding_id == wedding_id,
        GuestHousehold.id == household_id,
        GuestHousehold.deleted_at.is_(None),
    )


def get_household(
    db: Session,
    wedding_id: UUID,
    household_id: UUID,
    *,
    include_deleted: bool = False,
    for_update: bool = False,
) -> GuestHousehold | None:
    statement = select(GuestHousehold).where(
        GuestHousehold.wedding_id == wedding_id,
        GuestHousehold.id == household_id,
    )
    if not include_deleted:
        statement = statement.where(GuestHousehold.deleted_at.is_(None))
    if for_update:
        statement = statement.with_for_update()
    return db.scalar(statement)


def household_view(db: Session, household: GuestHousehold) -> dict:
    from app.modules.guest_invitations.service import invitation_summary

    event_ids = db.scalars(
        select(HouseholdEventInvitation.event_id)
        .where(
            HouseholdEventInvitation.wedding_id == household.wedding_id,
            HouseholdEventInvitation.household_id == household.id,
        )
        .order_by(HouseholdEventInvitation.event_id)
    ).all()
    rsvp = db.scalar(
        select(RsvpResponse).where(
            RsvpResponse.wedding_id == household.wedding_id,
            RsvpResponse.household_id == household.id,
        )
    )
    return {
        "id": str(household.id),
        "wedding_id": str(household.wedding_id),
        "contact_name": household.contact_name,
        "email": household.email,
        "phone_number": household.phone_number,
        "permitted_attendees": household.permitted_attendee_count,
        "notes": household.notes,
        "created_by_user_id": str(household.created_by_user_id),
        "created_at": household.created_at.isoformat(),
        "updated_at": household.updated_at.isoformat(),
        "deleted_at": household.deleted_at.isoformat() if household.deleted_at else None,
        "invited_event_ids": [str(event_id) for event_id in event_ids],
        "rsvp": None
        if rsvp is None
        else {
            "status": rsvp.response_status,
            "attendee_count": rsvp.attendee_count,
            "responded_at": rsvp.responded_at.isoformat() if rsvp.responded_at else None,
        },
        "invitation": invitation_summary(db, household.wedding_id, household.id),
    }


def list_households(
    db: Session,
    wedding_id: UUID,
    *,
    page: int,
    limit: int,
    search: str | None,
    event_id: UUID | None,
    rsvp_status: str | None,
    include_deleted: bool,
    sort_by: str,
    sort_order: str,
) -> tuple[Sequence[GuestHousehold], int]:
    filters = [GuestHousehold.wedding_id == wedding_id]
    if not include_deleted:
        filters.append(GuestHousehold.deleted_at.is_(None))
    if search:
        term = search.strip()
        filters.append(
            or_(
                GuestHousehold.contact_name.icontains(term),
                GuestHousehold.email.icontains(term),
                GuestHousehold.phone_number.icontains(term),
            )
        )
    if event_id:
        filters.append(
            select(HouseholdEventInvitation.id)
            .where(
                HouseholdEventInvitation.wedding_id == wedding_id,
                HouseholdEventInvitation.household_id == GuestHousehold.id,
                HouseholdEventInvitation.event_id == event_id,
            )
            .exists()
        )
    if rsvp_status == "PENDING":
        filters.append(
            ~select(RsvpResponse.id)
            .where(
                RsvpResponse.wedding_id == wedding_id,
                RsvpResponse.household_id == GuestHousehold.id,
                RsvpResponse.response_status.in_(["ACCEPTED", "DECLINED"]),
            )
            .exists()
        )
    elif rsvp_status:
        filters.append(
            select(RsvpResponse.id)
            .where(
                RsvpResponse.wedding_id == wedding_id,
                RsvpResponse.household_id == GuestHousehold.id,
                RsvpResponse.response_status == rsvp_status,
            )
            .exists()
        )

    order_column = GuestHousehold.contact_name if sort_by == "contact_name" else GuestHousehold.created_at
    order_expression = order_column.desc() if sort_order == "desc" else order_column.asc()
    households = db.scalars(
        select(GuestHousehold)
        .where(and_(*filters))
        .order_by(order_expression, GuestHousehold.id)
        .offset((page - 1) * limit)
        .limit(limit)
    ).all()
    total = db.scalar(select(func.count()).select_from(GuestHousehold).where(and_(*filters))) or 0
    return households, total


def replace_event_invitations(
    db: Session,
    household: GuestHousehold,
    event_ids: list[UUID],
) -> None:
    db.query(HouseholdEventInvitation).filter(
        HouseholdEventInvitation.wedding_id == household.wedding_id,
        HouseholdEventInvitation.household_id == household.id,
    ).delete(synchronize_session=False)
    db.add_all(
        [
            HouseholdEventInvitation(
                wedding_id=household.wedding_id,
                household_id=household.id,
                event_id=event_id,
            )
            for event_id in event_ids
        ]
    )


def accepted_rsvp_for_update(db: Session, wedding_id: UUID, household_id: UUID) -> RsvpResponse | None:
    return db.scalar(
        select(RsvpResponse)
        .where(
            RsvpResponse.wedding_id == wedding_id,
            RsvpResponse.household_id == household_id,
            RsvpResponse.response_status == "ACCEPTED",
        )
        .with_for_update()
    )


def soft_delete_household(household: GuestHousehold) -> None:
    household.deleted_at = datetime.now().astimezone()

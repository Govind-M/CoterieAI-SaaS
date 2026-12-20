from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.errors import success
from app.database.session import get_db
from app.dependencies import GuestsManage, GuestsView
from app.modules.guests.schemas import CreateGuestRequest, ReplaceGuestEventsRequest, UpdateGuestRequest
from app.modules.guests.service import create_guest, delete_guest, get_guest, list_guests, replace_guest_events, update_guest


router = APIRouter(prefix="/api/v1/weddings/{wedding_id}/guests", tags=["Guest households"])


@router.post("", status_code=201)
def create_household(
    wedding_id: UUID,
    data: CreateGuestRequest,
    current_user: GuestsManage,
    db: Session = Depends(get_db),
) -> dict:
    return success(
        create_guest(db, wedding_id, current_user.user_id, data),
        "Guest household created successfully.",
    )


@router.get("")
def get_households(
    wedding_id: UUID,
    _: GuestsView,
    db: Session = Depends(get_db),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    search: str | None = Query(default=None, max_length=150),
    event_id: UUID | None = None,
    rsvp_status: Literal["PENDING", "ACCEPTED", "DECLINED"] | None = None,
    include_deleted: bool = False,
    sort_by: Literal["contact_name", "created_at"] = "contact_name",
    sort_order: Literal["asc", "desc"] = "asc",
) -> dict:
    households, total = list_guests(
        db,
        wedding_id,
        page=page,
        limit=limit,
        search=search,
        event_id=event_id,
        rsvp_status=rsvp_status,
        include_deleted=include_deleted,
        sort_by=sort_by,
        sort_order=sort_order,
    )
    response = success(households, "Guest households retrieved successfully.")
    response["meta"] = {
        "page": page,
        "limit": limit,
        "total": total,
        "total_pages": (total + limit - 1) // limit,
    }
    return response


@router.get("/{household_id}")
def get_household(
    wedding_id: UUID,
    household_id: UUID,
    _: GuestsView,
    db: Session = Depends(get_db),
    include_deleted: bool = False,
) -> dict:
    return success(
        get_guest(db, wedding_id, household_id, include_deleted),
        "Guest household retrieved successfully.",
    )


@router.patch("/{household_id}")
def update_household(
    wedding_id: UUID,
    household_id: UUID,
    data: UpdateGuestRequest,
    _: GuestsManage,
    db: Session = Depends(get_db),
) -> dict:
    return success(
        update_guest(db, wedding_id, household_id, data),
        "Guest household updated successfully.",
    )


@router.put("/{household_id}/events")
def update_household_events(
    wedding_id: UUID,
    household_id: UUID,
    data: ReplaceGuestEventsRequest,
    _: GuestsManage,
    db: Session = Depends(get_db),
) -> dict:
    return success(
        replace_guest_events(db, wedding_id, household_id, data),
        "Guest event invitations updated successfully.",
    )


@router.delete("/{household_id}")
def delete_household(
    wedding_id: UUID,
    household_id: UUID,
    _: GuestsManage,
    db: Session = Depends(get_db),
) -> dict:
    return success(delete_guest(db, wedding_id, household_id), "Guest household deleted successfully.")

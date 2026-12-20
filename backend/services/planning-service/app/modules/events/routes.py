from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from pydantic import AwareDatetime
from sqlalchemy.orm import Session

from app.core.errors import success
from app.database import get_db
from app.dependencies import EventsManage, EventsView, IdempotencyKey
from app.modules.events import service
from app.modules.events.schemas import CreateEventRequest, UpdateEventRequest


router = APIRouter(prefix="/api/v1/weddings/{wedding_id}/events", tags=["Events"])


@router.post("", status_code=201)
def create_event(
    wedding_id: UUID,
    data: CreateEventRequest,
    current_user: EventsManage,
    idempotency_key: IdempotencyKey,
    db: Session = Depends(get_db),
) -> dict:
    event = service.create_event(
        db,
        current_user.user_id,
        wedding_id,
        data,
        idempotency_key,
    )
    return success(event, "Event created successfully.")


@router.get("")
def list_events(
    wedding_id: UUID,
    _: EventsView,
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=10, ge=1, le=100),
    search: str | None = Query(default=None, max_length=200),
    date_from: AwareDatetime | None = None,
    date_to: AwareDatetime | None = None,
    include_deleted: bool = False,
    sort_by: Literal["start_at", "name", "created_at"] = "start_at",
    sort_order: Literal["asc", "desc"] = "asc",
    db: Session = Depends(get_db),
) -> dict:
    events, meta = service.list_events(
        db,
        wedding_id,
        page=page,
        limit=limit,
        search=search,
        date_from=date_from,
        date_to=date_to,
        include_deleted=include_deleted,
        sort_by=sort_by,
        sort_order=sort_order,
    )
    return success(events, "Events retrieved successfully.", meta)


@router.get("/{event_id}")
def get_event(
    wedding_id: UUID,
    event_id: UUID,
    _: EventsView,
    include_deleted: bool = False,
    db: Session = Depends(get_db),
) -> dict:
    event = service.get_event(db, wedding_id, event_id, include_deleted=include_deleted)
    return success(event, "Event retrieved successfully.")


@router.patch("/{event_id}")
def update_event(
    wedding_id: UUID,
    event_id: UUID,
    data: UpdateEventRequest,
    _: EventsManage,
    db: Session = Depends(get_db),
) -> dict:
    event = service.update_event(db, wedding_id, event_id, data)
    return success(event, "Event updated successfully.")


@router.delete("/{event_id}")
def delete_event(
    wedding_id: UUID,
    event_id: UUID,
    _: EventsManage,
    db: Session = Depends(get_db),
) -> dict:
    event = service.delete_event(db, wedding_id, event_id)
    return success(event, "Event deleted successfully.")

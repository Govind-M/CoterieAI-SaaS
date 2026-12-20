from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.errors import success
from app.database import get_db
from app.dependencies import EventsManage, EventsView, IdempotencyKey
from app.modules.schedules import service
from app.modules.schedules.schemas import CreateScheduleRequest, ReplaceScheduleRequest, UpdateScheduleRequest


router = APIRouter(prefix="/api/v1/weddings/{wedding_id}/events/{event_id}/schedule", tags=["Event schedules"])


@router.post("", status_code=201)
def create_schedule(wedding_id: UUID, event_id: UUID, data: CreateScheduleRequest, current_user: EventsManage, idempotency_key: IdempotencyKey, db: Session = Depends(get_db)) -> dict:
    return success(service.create_schedule(db, current_user.user_id, wedding_id, event_id, data, idempotency_key), "Schedule item created successfully.")


@router.get("")
def list_schedule(wedding_id: UUID, event_id: UUID, _: EventsView, page: int = Query(default=1, ge=1), limit: int = Query(default=10, ge=1, le=100), include_deleted: bool = False, sort_order: Literal["asc", "desc"] = "asc", db: Session = Depends(get_db)) -> dict:
    schedules, meta = service.list_schedules(db, wedding_id, event_id, page=page, limit=limit, include_deleted=include_deleted, sort_order=sort_order)
    return success(schedules, "Schedule retrieved successfully.", meta)


@router.patch("/{schedule_id}")
def update_schedule(wedding_id: UUID, event_id: UUID, schedule_id: UUID, data: UpdateScheduleRequest, _: EventsManage, db: Session = Depends(get_db)) -> dict:
    return success(service.update_schedule(db, wedding_id, event_id, schedule_id, data), "Schedule item updated successfully.")


@router.delete("/{schedule_id}")
def delete_schedule(wedding_id: UUID, event_id: UUID, schedule_id: UUID, _: EventsManage, db: Session = Depends(get_db)) -> dict:
    return success(service.delete_schedule(db, wedding_id, event_id, schedule_id), "Schedule item deleted successfully.")


@router.put("")
def replace_schedule(wedding_id: UUID, event_id: UUID, data: ReplaceScheduleRequest, _: EventsManage, db: Session = Depends(get_db)) -> dict:
    return success(service.replace_schedule(db, wedding_id, event_id, data), "Schedule replaced successfully.")

from datetime import datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Event, EventSchedule, IdempotencyRecord


def get_event(db: Session, wedding_id: UUID, event_id: UUID, *, include_deleted: bool = False) -> Event | None:
    query = select(Event).where(Event.id == event_id, Event.wedding_id == wedding_id)
    if not include_deleted:
        query = query.where(Event.deleted_at.is_(None))
    return db.scalar(query)


def get_schedule(db: Session, wedding_id: UUID, event_id: UUID, schedule_id: UUID, *, include_deleted: bool = False) -> EventSchedule | None:
    query = select(EventSchedule).where(
        EventSchedule.id == schedule_id,
        EventSchedule.wedding_id == wedding_id,
        EventSchedule.event_id == event_id,
    )
    if not include_deleted:
        query = query.where(EventSchedule.deleted_at.is_(None))
    return db.scalar(query)


def list_schedules(
    db: Session,
    wedding_id: UUID,
    event_id: UUID,
    *,
    page: int,
    limit: int,
    include_deleted: bool,
    sort_order: str,
) -> tuple[list[EventSchedule], int]:
    conditions = [EventSchedule.wedding_id == wedding_id, EventSchedule.event_id == event_id]
    if not include_deleted:
        conditions.append(EventSchedule.deleted_at.is_(None))

    ordering = EventSchedule.start_at.desc() if sort_order == "desc" else EventSchedule.start_at.asc()
    total = db.scalar(select(func.count()).select_from(EventSchedule).where(*conditions)) or 0
    schedules = db.scalars(
        select(EventSchedule)
        .where(*conditions)
        .order_by(ordering, EventSchedule.display_order.asc(), EventSchedule.id)
        .offset((page - 1) * limit)
        .limit(limit)
    ).all()
    return list(schedules), total


def active_schedules(db: Session, wedding_id: UUID, event_id: UUID) -> list[EventSchedule]:
    return list(db.scalars(
        select(EventSchedule)
        .where(
            EventSchedule.wedding_id == wedding_id,
            EventSchedule.event_id == event_id,
            EventSchedule.deleted_at.is_(None),
        )
        .with_for_update()
    ).all())


def get_idempotency_record(db: Session, user_id: UUID, wedding_id: UUID, idempotency_key: str) -> IdempotencyRecord | None:
    return db.scalar(
        select(IdempotencyRecord)
        .where(
            IdempotencyRecord.subject_id == user_id,
            IdempotencyRecord.wedding_id == wedding_id,
            IdempotencyRecord.operation == "EVENT_SCHEDULE_CREATE",
            IdempotencyRecord.idempotency_key == idempotency_key,
        )
        .with_for_update()
    )

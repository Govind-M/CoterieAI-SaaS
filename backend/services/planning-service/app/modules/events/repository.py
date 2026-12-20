from datetime import datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Event, IdempotencyRecord


def get_event(db: Session, wedding_id: UUID, event_id: UUID, *, include_deleted: bool = False) -> Event | None:
    query = select(Event).where(Event.id == event_id, Event.wedding_id == wedding_id)
    if not include_deleted:
        query = query.where(Event.deleted_at.is_(None))
    return db.scalar(query)


def list_events(
    db: Session,
    wedding_id: UUID,
    *,
    page: int,
    limit: int,
    search: str | None,
    date_from: datetime | None,
    date_to: datetime | None,
    include_deleted: bool,
    sort_by: str,
    sort_order: str,
) -> tuple[list[Event], int]:
    conditions = [Event.wedding_id == wedding_id]

    if not include_deleted:
        conditions.append(Event.deleted_at.is_(None))
    if search:
        conditions.append(Event.name.icontains(search, autoescape=True))
    if date_from is not None:
        conditions.append(Event.start_at >= date_from)
    if date_to is not None:
        conditions.append(Event.start_at <= date_to)

    sort_column = getattr(Event, sort_by)
    ordering = sort_column.desc() if sort_order == "desc" else sort_column.asc()

    total = db.scalar(select(func.count()).select_from(Event).where(*conditions)) or 0
    events = db.scalars(
        select(Event)
        .where(*conditions)
        .order_by(ordering.nulls_last(), Event.id)
        .offset((page - 1) * limit)
        .limit(limit)
    ).all()
    return list(events), total


def get_idempotency_record(
    db: Session,
    user_id: UUID,
    wedding_id: UUID,
    operation: str,
    idempotency_key: str,
) -> IdempotencyRecord | None:
    return db.scalar(
        select(IdempotencyRecord)
        .where(
            IdempotencyRecord.subject_id == user_id,
            IdempotencyRecord.wedding_id == wedding_id,
            IdempotencyRecord.operation == operation,
            IdempotencyRecord.idempotency_key == idempotency_key,
        )
        .with_for_update()
    )

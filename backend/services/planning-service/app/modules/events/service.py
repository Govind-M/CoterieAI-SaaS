import hashlib
import json
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.models import Event, IdempotencyRecord
from app.modules.events import repository
from app.modules.events.schemas import CreateEventRequest, EventResponse, UpdateEventRequest


def serialize_event(event: Event) -> dict:
    return EventResponse.model_validate(event).model_dump(mode="json")


def request_fingerprint(data: CreateEventRequest) -> str:
    content = json.dumps(data.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def create_event(
    db: Session,
    user_id: UUID,
    wedding_id: UUID,
    data: CreateEventRequest,
    idempotency_key: str,
) -> dict:
    operation = "EVENT_CREATE"
    fingerprint = request_fingerprint(data)
    now = datetime.now(timezone.utc)

    try:
        existing = repository.get_idempotency_record(
            db, user_id, wedding_id, operation, idempotency_key
        )
        if existing is not None:
            if existing.expires_at > now:
                if existing.request_fingerprint != fingerprint:
                    raise ApiError(
                        409,
                        "IDEMPOTENCY_CONFLICT",
                        "This Idempotency-Key was already used with different event details.",
                    )
                return existing.response_payload
            db.delete(existing)
            db.flush()

        event = Event(
            id=uuid4(),
            wedding_id=wedding_id,
            created_by_user_id=user_id,
            **data.model_dump(),
        )
        db.add(event)
        db.flush()
        db.refresh(event)

        payload = serialize_event(event)
        db.add(
            IdempotencyRecord(
                id=uuid4(),
                subject_id=user_id,
                wedding_id=wedding_id,
                operation=operation,
                idempotency_key=idempotency_key,
                request_fingerprint=fingerprint,
                response_status=201,
                response_payload=payload,
                expires_at=now + timedelta(hours=24),
            )
        )
        db.commit()
        return payload
    except ApiError:
        db.rollback()
        raise
    except IntegrityError:
        db.rollback()
        raise ApiError(409, "EVENT_CONFLICT", "The event could not be created. Please try again.") from None


def get_event(db: Session, wedding_id: UUID, event_id: UUID, *, include_deleted: bool) -> dict:
    event = repository.get_event(db, wedding_id, event_id, include_deleted=include_deleted)
    if event is None:
        raise ApiError(404, "EVENT_NOT_FOUND", "Event was not found.")
    return serialize_event(event)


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
) -> tuple[list[dict], dict]:
    if sort_by not in {"start_at", "name", "created_at"} or sort_order not in {"asc", "desc"}:
        raise ApiError(422, "INVALID_SORT", "Unsupported sorting option.")
    if date_from is not None and date_to is not None and date_from > date_to:
        raise ApiError(422, "INVALID_DATE_RANGE", "Date range is reversed.")

    events, total = repository.list_events(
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
    return [serialize_event(event) for event in events], {
        "page": page,
        "limit": limit,
        "total_items": total,
        "total_pages": (total + limit - 1) // limit,
    }


def update_event(db: Session, wedding_id: UUID, event_id: UUID, data: UpdateEventRequest) -> dict:
    event = repository.get_event(db, wedding_id, event_id)
    if event is None:
        raise ApiError(404, "EVENT_NOT_FOUND", "Event was not found.")

    values = data.model_dump(exclude_unset=True)
    start_at = values.get("start_at", event.start_at)
    end_at = values.get("end_at", event.end_at)
    if end_at is not None and (start_at is None or end_at <= start_at):
        raise ApiError(
            422,
            "INVALID_EVENT_PERIOD",
            "Event end requires a start and must be later.",
        )

    for field_name, value in values.items():
        setattr(event, field_name, value)

    db.commit()
    db.refresh(event)
    return serialize_event(event)


def delete_event(db: Session, wedding_id: UUID, event_id: UUID) -> dict:
    event = repository.get_event(db, wedding_id, event_id)
    if event is None:
        raise ApiError(404, "EVENT_NOT_FOUND", "Event was not found.")

    event.deleted_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(event)
    return {"id": str(event.id), "deleted_at": event.deleted_at.isoformat()}

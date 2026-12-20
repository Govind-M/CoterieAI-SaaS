import hashlib
import json
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.models import EventSchedule, IdempotencyRecord
from app.modules.schedules import repository
from app.modules.schedules.schemas import CreateScheduleRequest, ReplaceScheduleRequest, ScheduleResponse, UpdateScheduleRequest


def serialize_schedule(schedule: EventSchedule) -> dict:
    return ScheduleResponse.model_validate(schedule).model_dump(mode="json")


def request_fingerprint(event_id: UUID, data: CreateScheduleRequest) -> str:
    content = json.dumps({"event_id": str(event_id), "data": data.model_dump(mode="json")}, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def require_event(db: Session, wedding_id: UUID, event_id: UUID, *, include_deleted: bool = False) -> None:
    if repository.get_event(db, wedding_id, event_id, include_deleted=include_deleted) is None:
        raise ApiError(404, "EVENT_NOT_FOUND", "Event was not found.")


def create_schedule(db: Session, user_id: UUID, wedding_id: UUID, event_id: UUID, data: CreateScheduleRequest, idempotency_key: str) -> dict:
    fingerprint = request_fingerprint(event_id, data)
    now = datetime.now(timezone.utc)
    try:
        existing = repository.get_idempotency_record(db, user_id, wedding_id, idempotency_key)
        if existing is not None:
            if existing.expires_at > now:
                if existing.request_fingerprint != fingerprint:
                    raise ApiError(409, "IDEMPOTENCY_CONFLICT", "This Idempotency-Key was already used with different schedule details.")
                return existing.response_payload
            db.delete(existing)
            db.flush()

        require_event(db, wedding_id, event_id)
        schedule = EventSchedule(id=uuid4(), wedding_id=wedding_id, event_id=event_id, **data.model_dump())
        db.add(schedule)
        db.flush()
        db.refresh(schedule)
        payload = serialize_schedule(schedule)
        db.add(IdempotencyRecord(
            id=uuid4(), subject_id=user_id, wedding_id=wedding_id, operation="EVENT_SCHEDULE_CREATE",
            idempotency_key=idempotency_key, request_fingerprint=fingerprint, response_status=201,
            response_payload=payload, expires_at=now + timedelta(hours=24),
        ))
        db.commit()
        return payload
    except ApiError:
        db.rollback()
        raise
    except IntegrityError:
        db.rollback()
        raise ApiError(409, "SCHEDULE_CONFLICT", "The schedule item could not be created. Please try again.") from None


def list_schedules(db: Session, wedding_id: UUID, event_id: UUID, *, page: int, limit: int, include_deleted: bool, sort_order: str) -> tuple[list[dict], dict]:
    require_event(db, wedding_id, event_id, include_deleted=include_deleted)
    schedules, total = repository.list_schedules(db, wedding_id, event_id, page=page, limit=limit, include_deleted=include_deleted, sort_order=sort_order)
    return [serialize_schedule(schedule) for schedule in schedules], {"page": page, "limit": limit, "total_items": total, "total_pages": (total + limit - 1) // limit}


def update_schedule(db: Session, wedding_id: UUID, event_id: UUID, schedule_id: UUID, data: UpdateScheduleRequest) -> dict:
    require_event(db, wedding_id, event_id)
    schedule = repository.get_schedule(db, wedding_id, event_id, schedule_id)
    if schedule is None:
        raise ApiError(404, "SCHEDULE_NOT_FOUND", "Schedule item was not found.")
    values = data.model_dump(exclude_unset=True)
    start_at = values.get("start_at", schedule.start_at)
    end_at = values.get("end_at", schedule.end_at)
    if end_at is not None and end_at <= start_at:
        raise ApiError(422, "INVALID_SCHEDULE_PERIOD", "Schedule end must be later than its start.")
    for field_name, value in values.items():
        setattr(schedule, field_name, value)
    db.commit()
    db.refresh(schedule)
    return serialize_schedule(schedule)


def delete_schedule(db: Session, wedding_id: UUID, event_id: UUID, schedule_id: UUID) -> dict:
    require_event(db, wedding_id, event_id)
    schedule = repository.get_schedule(db, wedding_id, event_id, schedule_id)
    if schedule is None:
        raise ApiError(404, "SCHEDULE_NOT_FOUND", "Schedule item was not found.")
    schedule.deleted_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(schedule)
    return {"id": str(schedule.id), "deleted_at": schedule.deleted_at.isoformat()}


def replace_schedule(db: Session, wedding_id: UUID, event_id: UUID, data: ReplaceScheduleRequest) -> list[dict]:
    try:
        require_event(db, wedding_id, event_id)
        existing = {schedule.id: schedule for schedule in repository.active_schedules(db, wedding_id, event_id)}
        requested_ids = {item.id for item in data.items}
        unknown_ids = requested_ids - set(existing)
        if unknown_ids:
            raise ApiError(404, "SCHEDULE_NOT_FOUND", "One or more schedule items were not found.")
        for schedule in existing.values():
            if schedule.id not in requested_ids:
                schedule.deleted_at = datetime.now(timezone.utc)
        for item in data.items:
            schedule = existing[item.id]
            for field_name, value in item.model_dump(exclude={"id"}).items():
                setattr(schedule, field_name, value)
        db.commit()
        return [serialize_schedule(existing[item.id]) for item in data.items]
    except ApiError:
        db.rollback()
        raise

import hashlib
import json
from datetime import date, datetime, timedelta, timezone
from uuid import UUID, uuid4

from fastapi.encoders import jsonable_encoder
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.core.wedding_authorization import authorize_wedding_access
from app.models import Event, IdempotencyRecord, Task, TaskAssignment
from app.modules.tasks import repository
from app.modules.tasks.schemas import (
    CreateTaskRequest,
    ReplaceAssignmentsRequest,
    UpdateTaskRequest,
    UpdateOwnTaskProgressRequest,
)


def fingerprint(data: CreateTaskRequest) -> str:
    values = data.model_dump(mode="json")
    values["assigned_organiser_ids"].sort()
    return hashlib.sha256(
        json.dumps(values, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def validate_access(
    user_id: UUID,
    wedding_id: UUID,
    permission: str,
    assignees: list[UUID] | None = None,
) -> None:
    authorize_wedding_access(
        user_id,
        wedding_id,
        "tasks",
        permission,
        assignees or [],
    )


def create_task(
    db: Session,
    user_id: UUID,
    wedding_id: UUID,
    data: CreateTaskRequest,
    idempotency_key: str,
) -> dict:
    validate_access(
        user_id,
        wedding_id,
        "MANAGE",
        data.assigned_organiser_ids,
    )

    request_hash = fingerprint(data)
    now = datetime.now(timezone.utc)

    try:
        record = repository.get_idempotency_record(
            db,
            user_id,
            wedding_id,
            idempotency_key,
        )

        if record is not None:
            if record.expires_at > now:
                if record.request_fingerprint != request_hash:
                    raise ApiError(
                        409,
                        "IDEMPOTENCY_CONFLICT",
                        "This Idempotency-Key was already used with different task details.",
                    )
                return record.response_payload

            db.delete(record)
            db.flush()

        values = data.model_dump()
        assignees = values.pop("assigned_organiser_ids")

        if (
            values["event_id"] is not None
            and repository_event(db, wedding_id, values["event_id"]) is None
        ):
            raise ApiError(
                422,
                "INVALID_EVENT",
                "Choose an active event from this wedding workspace.",
            )

        if values["status"] == "COMPLETED":
            values["completed_at"] = now

        task = Task(
            id=uuid4(),
            wedding_id=wedding_id,
            created_by_user_id=user_id,
            **values,
        )
        db.add(task)
        db.flush()

        db.add_all(
            [
                TaskAssignment(
                    id=uuid4(),
                    wedding_id=wedding_id,
                    task_id=task.id,
                    user_id=assignee,
                    assigned_by_user_id=user_id,
                )
                for assignee in assignees
            ]
        )
        db.flush()

        payload = repository.task_views(db, wedding_id, [task])[0]
        json_payload = jsonable_encoder(payload)

        db.add(
            IdempotencyRecord(
                id=uuid4(),
                subject_id=user_id,
                wedding_id=wedding_id,
                operation="TASK_CREATE",
                idempotency_key=idempotency_key,
                request_fingerprint=request_hash,
                response_status=201,
                response_payload=json_payload,
                expires_at=now + timedelta(hours=24),
            )
        )

        db.commit()
        return json_payload

    except ApiError:
        db.rollback()
        raise

    except IntegrityError:
        db.rollback()
        raise ApiError(
            409,
            "TASK_CONFLICT",
            "The task could not be created. Please try again.",
        ) from None


def repository_event(
    db: Session,
    wedding_id: UUID,
    event_id: UUID,
) -> Event | None:
    return db.scalar(
        select(Event).where(
            Event.id == event_id,
            Event.wedding_id == wedding_id,
            Event.deleted_at.is_(None),
        )
    )


def get_task(
    db: Session,
    user_id: UUID,
    wedding_id: UUID,
    task_id: UUID,
    include_deleted: bool,
) -> dict:
    validate_access(user_id, wedding_id, "VIEW")

    task = repository.get_task(
        db,
        wedding_id,
        task_id,
        include_deleted=include_deleted,
    )

    if task is None:
        raise ApiError(404, "TASK_NOT_FOUND", "Task was not found.")

    return repository.task_views(db, wedding_id, [task])[0]


def list_tasks(
    db: Session,
    user_id: UUID,
    wedding_id: UUID,
    *,
    page: int,
    limit: int,
    search: str | None,
    status: str | None,
    priority: str | None,
    event_id: UUID | None,
    assigned_to: UUID | None,
    due_date_from: date | None,
    due_date_to: date | None,
    include_deleted: bool,
    sort_by: str,
    sort_order: str,
) -> tuple[list[dict], dict]:
    validate_access(user_id, wedding_id, "VIEW")

    if sort_by not in {"due_date", "title", "created_at"}:
        raise ApiError(422, "INVALID_SORT", "Unsupported sorting option.")

    if sort_order not in {"asc", "desc"}:
        raise ApiError(422, "INVALID_SORT", "Unsupported sorting option.")

    if due_date_from and due_date_to and due_date_from > due_date_to:
        raise ApiError(422, "INVALID_DATE_RANGE", "Due date range is reversed.")

    tasks, total = repository.list_tasks(
        db,
        wedding_id,
        page=page,
        limit=limit,
        search=search,
        status=status,
        priority=priority,
        event_id=event_id,
        assigned_to=assigned_to,
        due_date_from=due_date_from,
        due_date_to=due_date_to,
        include_deleted=include_deleted,
        sort_by=sort_by,
        sort_order=sort_order,
    )

    pagination = {
        "page": page,
        "limit": limit,
        "total_items": total,
        "total_pages": (total + limit - 1) // limit,
    }

    return repository.task_views(db, wedding_id, tasks), pagination


def update_task(
    db: Session,
    user_id: UUID,
    wedding_id: UUID,
    task_id: UUID,
    data: UpdateTaskRequest,
) -> dict:
    validate_access(user_id, wedding_id, "MANAGE")

    task = repository.get_task(db, wedding_id, task_id)

    if task is None:
        raise ApiError(404, "TASK_NOT_FOUND", "Task was not found.")

    values = data.model_dump(exclude_unset=True)

    if (
        values.get("event_id") is not None
        and repository_event(db, wedding_id, values["event_id"]) is None
    ):
        raise ApiError(
            422,
            "INVALID_EVENT",
            "Choose an active event from this wedding workspace.",
        )

    if "status" in values:
        values["completed_at"] = (
            task.completed_at or datetime.now(timezone.utc)
            if values["status"] == "COMPLETED"
            else None
        )

    for name, value in values.items():
        setattr(task, name, value)

    db.commit()
    db.refresh(task)

    return repository.task_views(db, wedding_id, [task])[0]


def update_own_task_progress(
    db: Session,
    user_id: UUID,
    wedding_id: UUID,
    task_id: UUID,
    data: UpdateOwnTaskProgressRequest,
) -> dict:
    validate_access(user_id, wedding_id, "VIEW")

    task = repository.get_task(db, wedding_id, task_id)
    if task is None:
        raise ApiError(404, "TASK_NOT_FOUND", "Task was not found.")

    is_assigned = db.scalar(
        select(TaskAssignment.id).where(
            TaskAssignment.wedding_id == wedding_id,
            TaskAssignment.task_id == task_id,
            TaskAssignment.user_id == user_id,
        )
    ) is not None
    if not is_assigned:
        raise ApiError(
            403,
            "TASK_PROGRESS_NOT_ALLOWED",
            "Only an organiser assigned to this task can update its progress.",
        )

    task.status = data.status
    task.completed_at = (
        task.completed_at or datetime.now(timezone.utc)
        if data.status == "COMPLETED"
        else None
    )
    db.commit()
    db.refresh(task)

    return repository.task_views(db, wedding_id, [task])[0]


def delete_task(
    db: Session,
    user_id: UUID,
    wedding_id: UUID,
    task_id: UUID,
) -> dict:
    validate_access(user_id, wedding_id, "MANAGE")

    task = repository.get_task(db, wedding_id, task_id)

    if task is None:
        raise ApiError(404, "TASK_NOT_FOUND", "Task was not found.")

    task.deleted_at = datetime.now(timezone.utc)
    db.commit()

    return {
        "id": str(task.id),
        "deleted_at": task.deleted_at.isoformat(),
    }


def replace_assignments(
    db: Session,
    user_id: UUID,
    wedding_id: UUID,
    task_id: UUID,
    data: ReplaceAssignmentsRequest,
) -> dict:
    assignees = list(data.assigned_organiser_ids)

    validate_access(user_id, wedding_id, "MANAGE", assignees)

    task = repository.get_task(db, wedding_id, task_id)

    if task is None:
        raise ApiError(404, "TASK_NOT_FOUND", "Task was not found.")

    requested = set(assignees)

    existing = set(
        db.scalars(
            select(TaskAssignment.user_id).where(
                TaskAssignment.wedding_id == wedding_id,
                TaskAssignment.task_id == task_id,
            )
        ).all()
    )

    db.execute(
        delete(TaskAssignment).where(
            TaskAssignment.wedding_id == wedding_id,
            TaskAssignment.task_id == task_id,
            TaskAssignment.user_id.not_in(requested),
        )
    )

    db.add_all(
        [
            TaskAssignment(
                id=uuid4(),
                wedding_id=wedding_id,
                task_id=task_id,
                user_id=assignee,
                assigned_by_user_id=user_id,
            )
            for assignee in requested - existing
        ]
    )

    db.commit()

    return repository.task_views(db, wedding_id, [task])[0]

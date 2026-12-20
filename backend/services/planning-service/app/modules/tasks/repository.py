from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Event, IdempotencyRecord, Task, TaskAssignment


def get_task(db: Session, wedding_id: UUID, task_id: UUID, *, include_deleted: bool = False) -> Task | None:
    query = select(Task).where(Task.id == task_id, Task.wedding_id == wedding_id)
    if not include_deleted:
        query = query.where(Task.deleted_at.is_(None))
    return db.scalar(query)


def list_tasks(db: Session, wedding_id: UUID, *, page: int, limit: int, search: str | None, status: str | None, priority: str | None, event_id: UUID | None, assigned_to: UUID | None, due_date_from, due_date_to, include_deleted: bool, sort_by: str, sort_order: str) -> tuple[list[Task], int]:
    conditions = [Task.wedding_id == wedding_id]
    if not include_deleted:
        conditions.append(Task.deleted_at.is_(None))
    if search:
        conditions.append(Task.title.icontains(search, autoescape=True))
    for column, value in ((Task.status, status), (Task.priority, priority), (Task.event_id, event_id)):
        if value is not None:
            conditions.append(column == value)
    if assigned_to is not None:
        conditions.append(select(TaskAssignment.id).where(TaskAssignment.wedding_id == wedding_id, TaskAssignment.task_id == Task.id, TaskAssignment.user_id == assigned_to).exists())
    if due_date_from is not None:
        conditions.append(Task.due_date >= due_date_from)
    if due_date_to is not None:
        conditions.append(Task.due_date <= due_date_to)
    total = db.scalar(select(func.count()).select_from(Task).where(*conditions)) or 0
    sort_column = getattr(Task, sort_by)
    ordering = sort_column.desc() if sort_order == "desc" else sort_column.asc()
    rows = db.scalars(select(Task).where(*conditions).order_by(ordering.nulls_last(), Task.id).offset((page - 1) * limit).limit(limit)).all()
    return list(rows), total


def task_views(db: Session, wedding_id: UUID, tasks: list[Task]) -> list[dict]:
    if not tasks:
        return []
    event_ids = {task.event_id for task in tasks if task.event_id is not None}
    events = {event.id: event for event in db.scalars(select(Event).where(Event.wedding_id == wedding_id, Event.id.in_(event_ids))).all()} if event_ids else {}
    assignments: dict[UUID, list[dict]] = {task.id: [] for task in tasks}
    rows = db.scalars(select(TaskAssignment).where(TaskAssignment.wedding_id == wedding_id, TaskAssignment.task_id.in_([task.id for task in tasks])).order_by(TaskAssignment.assigned_at, TaskAssignment.id)).all()
    for assignment in rows:
        assignments[assignment.task_id].append({"user_id": assignment.user_id, "assigned_by_user_id": assignment.assigned_by_user_id, "assigned_at": assignment.assigned_at})
    result = []
    for task in tasks:
        value = {column.name: getattr(task, column.name) for column in Task.__table__.columns}
        event = events.get(task.event_id)
        value["event"] = None if event is None else {"id": event.id, "name": event.name, "deleted": event.deleted_at is not None}
        value["assignments"] = assignments[task.id]
        result.append(value)
    return result


def get_idempotency_record(db: Session, user_id: UUID, wedding_id: UUID, key: str) -> IdempotencyRecord | None:
    return db.scalar(select(IdempotencyRecord).where(IdempotencyRecord.subject_id == user_id, IdempotencyRecord.wedding_id == wedding_id, IdempotencyRecord.operation == "TASK_CREATE", IdempotencyRecord.idempotency_key == key).with_for_update())

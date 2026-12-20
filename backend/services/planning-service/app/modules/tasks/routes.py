from datetime import date
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.errors import success
from app.database import get_db
from app.dependencies import IdempotencyKey, TasksManage, TasksView
from app.modules.tasks import service
from app.modules.tasks.schemas import CreateTaskRequest, ReplaceAssignmentsRequest, UpdateOwnTaskProgressRequest, UpdateTaskRequest


router = APIRouter(prefix="/api/v1/weddings/{wedding_id}/tasks", tags=["Tasks"])


@router.post("", status_code=201)
def create_task(wedding_id: UUID, data: CreateTaskRequest, current_user: TasksManage, idempotency_key: IdempotencyKey, db: Session = Depends(get_db)) -> dict:
    return success(service.create_task(db, current_user.user_id, wedding_id, data, idempotency_key), "Task created successfully.")


@router.get("")
def list_tasks(wedding_id: UUID, current_user: TasksView, page: int = Query(1, ge=1), limit: int = Query(10, ge=1, le=100), search: str | None = Query(None, max_length=200), status: Literal["PENDING", "IN_PROGRESS", "COMPLETED"] | None = None, priority: Literal["LOW", "MEDIUM", "HIGH"] | None = None, event_id: UUID | None = None, assigned_to: UUID | None = None, due_date_from: date | None = None, due_date_to: date | None = None, include_deleted: bool = False, sort_by: Literal["due_date", "title", "created_at"] = "due_date", sort_order: Literal["asc", "desc"] = "asc", db: Session = Depends(get_db)) -> dict:
    tasks, meta = service.list_tasks(db, current_user.user_id, wedding_id, page=page, limit=limit, search=search, status=status, priority=priority, event_id=event_id, assigned_to=assigned_to, due_date_from=due_date_from, due_date_to=due_date_to, include_deleted=include_deleted, sort_by=sort_by, sort_order=sort_order)
    return success(tasks, "Tasks retrieved successfully.", meta)


@router.get("/{task_id}")
def get_task(wedding_id: UUID, task_id: UUID, current_user: TasksView, include_deleted: bool = False, db: Session = Depends(get_db)) -> dict:
    return success(service.get_task(db, current_user.user_id, wedding_id, task_id, include_deleted), "Task retrieved successfully.")


@router.patch("/{task_id}")
def update_task(wedding_id: UUID, task_id: UUID, data: UpdateTaskRequest, current_user: TasksManage, db: Session = Depends(get_db)) -> dict:
    return success(service.update_task(db, current_user.user_id, wedding_id, task_id, data), "Task updated successfully.")


@router.patch("/{task_id}/progress")
def update_own_task_progress(wedding_id: UUID, task_id: UUID, data: UpdateOwnTaskProgressRequest, current_user: TasksView, db: Session = Depends(get_db)) -> dict:
    return success(service.update_own_task_progress(db, current_user.user_id, wedding_id, task_id, data), "Task progress updated successfully.")


@router.delete("/{task_id}")
def delete_task(wedding_id: UUID, task_id: UUID, current_user: TasksManage, db: Session = Depends(get_db)) -> dict:
    return success(service.delete_task(db, current_user.user_id, wedding_id, task_id), "Task deleted successfully.")


@router.put("/{task_id}/assignments")
def replace_task_assignments(wedding_id: UUID, task_id: UUID, data: ReplaceAssignmentsRequest, current_user: TasksManage, db: Session = Depends(get_db)) -> dict:
    return success(service.replace_assignments(db, current_user.user_id, wedding_id, task_id, data), "Task assignments updated successfully.")

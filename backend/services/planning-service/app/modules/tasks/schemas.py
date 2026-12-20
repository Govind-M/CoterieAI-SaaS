from datetime import date, datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


TaskStatus = Literal["PENDING", "IN_PROGRESS", "COMPLETED"]
TaskPriority = Literal["LOW", "MEDIUM", "HIGH"]


class TaskFields(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: Annotated[str | None, Field(min_length=1, max_length=200)] = None
    description: str | None = None
    event_id: UUID | None = None
    due_date: date | None = None
    priority: TaskPriority | None = None
    status: TaskStatus | None = None


class CreateTaskRequest(TaskFields):
    title: Annotated[str, Field(min_length=1, max_length=200)]
    priority: TaskPriority = "MEDIUM"
    status: TaskStatus = "PENDING"
    assigned_organiser_ids: list[UUID] = Field(default_factory=list, max_length=100)

    @model_validator(mode="after")
    def validate_assignees(self):
        if len(self.assigned_organiser_ids) != len(set(self.assigned_organiser_ids)):
            raise ValueError("An organiser can only be assigned once.")
        return self


class UpdateTaskRequest(TaskFields):
    @model_validator(mode="after")
    def validate_patch(self):
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided.")
        if any(getattr(self, name) is None for name in self.model_fields_set & {"title", "priority", "status"}):
            raise ValueError("Title, priority, and status cannot be null.")
        return self


class UpdateOwnTaskProgressRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: TaskStatus


class ReplaceAssignmentsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    assigned_organiser_ids: list[UUID] = Field(max_length=100)

    @model_validator(mode="after")
    def validate_assignees(self):
        if len(self.assigned_organiser_ids) != len(set(self.assigned_organiser_ids)):
            raise ValueError("An organiser can only be assigned once.")
        return self


class AssignmentResponse(BaseModel):
    user_id: UUID
    assigned_by_user_id: UUID
    assigned_at: datetime


class TaskEventResponse(BaseModel):
    id: UUID
    name: str
    deleted: bool


class TaskResponse(BaseModel):
    id: UUID
    wedding_id: UUID
    event_id: UUID | None
    title: str
    description: str | None
    due_date: date | None
    priority: TaskPriority
    status: TaskStatus
    completed_at: datetime | None
    created_by_user_id: UUID
    created_at: datetime
    updated_at: datetime
    deleted_at: datetime | None
    event: TaskEventResponse | None
    assignments: list[AssignmentResponse]

from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import WeddingMembership

from app.core.errors import ApiError
from app.core.planning_service_auth import verify_planning_service
from app.database import get_db
from app.modules.weddings import repository, service


router = APIRouter(
    prefix="/internal/v1",
    tags=["Internal planning authorization"],
    include_in_schema=False,
)


class PlanningAuthorizationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    organiser_user_id: UUID
    module: Literal["events", "tasks"]
    permission: Literal["VIEW", "MANAGE"]
    assignee_user_ids: list[UUID] = Field(default_factory=list, max_length=100)

    @model_validator(mode="after")
    def validate_assignee_request(self):
        if len(self.assignee_user_ids) != len(set(self.assignee_user_ids)):
            raise ValueError("Duplicate assignees are not allowed.")
        if self.assignee_user_ids and (self.module, self.permission) != ("tasks", "MANAGE"):
            raise ValueError("Assignee validation requires tasks management access.")
        return self


ServiceAuthenticated = Annotated[
    None,
    Depends(verify_planning_service),
]


def authorize_planning_request(
    db: Session,
    wedding_id: UUID,
    data: PlanningAuthorizationRequest,
) -> dict:
    _, membership = service.require_workspace_access(
        db,
        data.organiser_user_id,
        wedding_id,
    )

    stored_permissions = repository.get_stored_permissions(
        db,
        membership.id,
    )

    effective_permissions = service.effective_permissions(
        membership,
        stored_permissions,
    )

    actual_permission = effective_permissions[data.module]

    allowed_permissions = (
        {"MANAGE"}
        if data.permission == "MANAGE"
        else {"VIEW", "MANAGE"}
    )

    if actual_permission not in allowed_permissions:
        raise ApiError(
            403,
            "PLANNING_PERMISSION_DENIED",
            "Planning module permission is required.",
        )

    if data.assignee_user_ids:
        eligible = set(db.scalars(select(WeddingMembership.user_id).where(
            WeddingMembership.wedding_id == wedding_id,
            WeddingMembership.is_active.is_(True),
            WeddingMembership.role.in_(["ADMIN", "MANAGER"]),
            WeddingMembership.user_id.in_(data.assignee_user_ids),
        )).all())
        if eligible != set(data.assignee_user_ids):
            raise ApiError(422, "INVALID_ASSIGNEES", "One or more assignees are not active wedding organisers.")

    return {
        "wedding_id": str(wedding_id),
        "organiser_user_id": str(data.organiser_user_id),
        "module": data.module,
        "permission": data.permission,
        "authorised": True,
    }


@router.post("/weddings/{wedding_id}/planning-authorization")
def authorize_planning_access(
    wedding_id: UUID,
    data: PlanningAuthorizationRequest,
    _: ServiceAuthenticated,
    db: Session = Depends(get_db),
) -> dict:
    result = authorize_planning_request(
        db,
        wedding_id,
        data,
    )

    return {
        "success": True,
        "message": "Planning access authorized.",
        "data": result,
    }

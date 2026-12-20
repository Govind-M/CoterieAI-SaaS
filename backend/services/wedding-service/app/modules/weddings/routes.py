from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import CurrentUser, IdempotencyKey
from app.modules.weddings import service
from app.modules.weddings.schemas import (
    ChangeMemberRoleRequest,
    CreateWeddingRequest,
    ReplacePermissionsRequest,
    UpdateSettingsRequest,
    UpdateWeddingRequest,
)


router = APIRouter(
    prefix="/api/v1",
    tags=["Wedding workspace"],
)


def success(
    data: object,
    message: str,
    meta: dict | None = None,
) -> dict:
    response = {
        "success": True,
        "message": message,
        "data": data,
    }

    if meta is not None:
        response["meta"] = meta

    return response


@router.post("/weddings", status_code=201)
def create_wedding(
    data: CreateWeddingRequest,
    current_user: CurrentUser,
    idempotency_key: IdempotencyKey,
    db: Session = Depends(get_db),
) -> dict:
    workspace = service.create_workspace(
        db,
        current_user.user_id,
        data,
        idempotency_key,
    )

    return success(
        workspace,
        "Wedding workspace created successfully.",
    )


@router.get("/me/wedding")
def current_wedding(
    current_user: CurrentUser,
    db: Session = Depends(get_db),
) -> dict:
    workspace = service.current_workspace(
        db,
        current_user.user_id,
    )

    if workspace is None:
        return success(
            None,
            "No active wedding workspace was found.",
        )

    return success(
        workspace,
        "Current wedding workspace retrieved successfully.",
    )


@router.get("/weddings/{wedding_id}")
def get_wedding(
    wedding_id: UUID,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
) -> dict:
    wedding = service.wedding_details(
        db,
        current_user.user_id,
        wedding_id,
    )

    return success(
        wedding,
        "Wedding details retrieved successfully.",
    )


@router.patch("/weddings/{wedding_id}")
def update_wedding(
    wedding_id: UUID,
    data: UpdateWeddingRequest,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
) -> dict:
    wedding = service.update_wedding(
        db,
        current_user.user_id,
        wedding_id,
        data,
    )

    return success(
        wedding,
        "Wedding details updated successfully.",
    )


@router.get("/weddings/{wedding_id}/settings")
def get_wedding_settings(
    wedding_id: UUID,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
) -> dict:
    settings = service.wedding_settings(
        db,
        current_user.user_id,
        wedding_id,
    )

    return success(
        settings,
        "Wedding settings retrieved successfully.",
    )


@router.patch("/weddings/{wedding_id}/settings")
def update_wedding_settings(
    wedding_id: UUID,
    data: UpdateSettingsRequest,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
) -> dict:
    settings = service.update_wedding_settings(
        db,
        current_user.user_id,
        wedding_id,
        data,
    )

    return success(
        settings,
        "Wedding settings updated successfully.",
    )


@router.get("/weddings/{wedding_id}/members")
def list_members(
    wedding_id: UUID,
    current_user: CurrentUser,
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> dict:
    members, meta = service.list_members(
        db,
        current_user.user_id,
        wedding_id,
        page,
        limit,
    )

    return success(
        members,
        "Wedding members retrieved successfully.",
        meta,
    )


@router.get("/weddings/{wedding_id}/task-assignees")
def list_task_assignees(
    wedding_id: UUID,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
) -> dict:
    members = service.task_assignees(db, current_user.user_id, wedding_id)
    return success(members, "Eligible task assignees retrieved successfully.")


@router.get("/weddings/{wedding_id}/members/{membership_id}")
def get_member(
    wedding_id: UUID,
    membership_id: UUID,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
) -> dict:
    member = service.get_member(
        db,
        current_user.user_id,
        wedding_id,
        membership_id,
    )

    return success(
        member,
        "Wedding member retrieved successfully.",
    )


@router.patch("/weddings/{wedding_id}/members/{membership_id}")
def change_member_role(
    wedding_id: UUID,
    membership_id: UUID,
    data: ChangeMemberRoleRequest,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
) -> dict:
    member = service.change_member_role(
        db,
        current_user.user_id,
        wedding_id,
        membership_id,
        data,
    )

    return success(
        member,
        "Wedding member role updated successfully.",
    )


@router.delete("/weddings/{wedding_id}/members/{membership_id}")
def deactivate_member(
    wedding_id: UUID,
    membership_id: UUID,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
) -> dict:
    member = service.deactivate_member(
        db,
        current_user.user_id,
        wedding_id,
        membership_id,
    )

    return success(
        member,
        "Wedding member deactivated successfully.",
    )


@router.post("/weddings/{wedding_id}/leave")
def leave_workspace(
    wedding_id: UUID,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
) -> dict:
    membership = service.leave_workspace(
        db,
        current_user.user_id,
        wedding_id,
    )

    return success(
        membership,
        "You left the wedding workspace successfully.",
    )


@router.get(
    "/weddings/{wedding_id}/members/{membership_id}/permissions"
)
def get_member_permissions(
    wedding_id: UUID,
    membership_id: UUID,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
) -> dict:
    permissions = service.get_member_permissions(
        db,
        current_user.user_id,
        wedding_id,
        membership_id,
    )

    return success(
        permissions,
        "Member permissions retrieved successfully.",
    )


@router.put(
    "/weddings/{wedding_id}/members/{membership_id}/permissions"
)
def replace_member_permissions(
    wedding_id: UUID,
    membership_id: UUID,
    data: ReplacePermissionsRequest,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
) -> dict:
    permissions = service.replace_member_permissions(
        db,
        current_user.user_id,
        wedding_id,
        membership_id,
        data,
    )

    return success(
        permissions,
        "Member permissions updated successfully.",
    )

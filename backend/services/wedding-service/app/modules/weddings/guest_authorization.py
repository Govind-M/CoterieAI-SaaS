from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.core.guest_service_auth import verify_guest_service
from app.database import get_db
from app.modules.weddings import repository, service


router = APIRouter(
    prefix="/internal/v1",
    tags=["Internal guest authorization"],
    include_in_schema=False,
)


class GuestAuthorizationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    organiser_user_id: UUID
    permission: Literal["VIEW", "MANAGE"]


def guest_invitation_context(db: Session, wedding_id: UUID) -> dict:
    wedding = repository.get_active_wedding(db, wedding_id)
    if wedding is None:
        raise ApiError(404, "WORKSPACE_NOT_FOUND", "Wedding workspace was not found.")
    settings = repository.get_settings(db, wedding_id)
    if settings is None:
        raise ApiError(503, "SETTINGS_UNAVAILABLE", "Wedding workspace settings are unavailable.")
    return {
        "wedding_id": str(wedding.id),
        "wedding_title": f"{wedding.bride_name} & {wedding.groom_name}'s Wedding",
        "bride_name": wedding.bride_name,
        "groom_name": wedding.groom_name,
        "welcome_message": wedding.welcome_message,
        "timezone": settings.timezone,
        "rsvp_submissions_open": settings.rsvp_submissions_open,
    }


ServiceAuthenticated = Annotated[None, Depends(verify_guest_service)]


def authorize_guest_request(
    db: Session,
    wedding_id: UUID,
    data: GuestAuthorizationRequest,
) -> dict:
    _, membership = service.require_workspace_access(db, data.organiser_user_id, wedding_id)
    stored_permissions = repository.get_stored_permissions(db, membership.id)
    actual_permission = service.effective_permissions(membership, stored_permissions)["guests"]
    allowed = {"MANAGE"} if data.permission == "MANAGE" else {"VIEW", "MANAGE"}

    if actual_permission not in allowed:
        raise ApiError(403, "GUEST_PERMISSION_DENIED", "Guests permission is required.")

    return {
        "wedding_id": str(wedding_id),
        "organiser_user_id": str(data.organiser_user_id),
        "module": "guests",
        "permission": data.permission,
        "authorised": True,
    }


@router.post("/weddings/{wedding_id}/guest-authorization")
def authorize_guest_access(
    wedding_id: UUID,
    data: GuestAuthorizationRequest,
    _: ServiceAuthenticated,
    db: Session = Depends(get_db),
) -> dict:
    return {
        "success": True,
        "message": "Guest access authorized.",
        "data": authorize_guest_request(db, wedding_id, data),
    }


@router.get("/weddings/{wedding_id}/guest-invitation-context")
def get_guest_invitation_context(
    wedding_id: UUID,
    _: ServiceAuthenticated,
    db: Session = Depends(get_db),
) -> dict:
    return {
        "success": True,
        "message": "Guest invitation context retrieved.",
        "data": guest_invitation_context(db, wedding_id),
    }

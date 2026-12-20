from typing import Annotated, Literal
from uuid import UUID

from fastapi import Depends, Request

from app.core.authentication import Principal, verify_identity
from app.core.wedding_authorization import authorize_guest_access


def get_current_user(request: Request) -> Principal:
    return verify_identity(request.headers.get("Authorization", ""))


CurrentUser = Annotated[Principal, Depends(get_current_user)]


def require_guest_permission(permission: Literal["VIEW", "MANAGE"]):
    def dependency(wedding_id: UUID, current_user: CurrentUser) -> Principal:
        authorize_guest_access(current_user.user_id, wedding_id, permission)
        return current_user

    return dependency


GuestsView = Annotated[Principal, Depends(require_guest_permission("VIEW"))]
GuestsManage = Annotated[Principal, Depends(require_guest_permission("MANAGE"))]

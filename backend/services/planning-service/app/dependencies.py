from typing import Annotated, Literal
from uuid import UUID

from fastapi import Depends, Header, Request

from app.core.authentication import Principal, verify_identity
from app.core.wedding_authorization import authorize_wedding_access


def get_current_user(request: Request) -> Principal:
    return verify_identity(
        request.headers.get("Authorization", "")
    )


CurrentUser = Annotated[
    Principal,
    Depends(get_current_user),
]


def get_idempotency_key(
    value: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> str:
    if (
        value is None
        or not 1 <= len(value) <= 200
        or any(ord(character) < 33 or ord(character) > 126 for character in value)
    ):
        from app.core.errors import ApiError

        raise ApiError(
            422,
            "IDEMPOTENCY_KEY_REQUIRED",
            "Provide a valid Idempotency-Key header.",
        )

    return value


IdempotencyKey = Annotated[str, Depends(get_idempotency_key)]


def require_wedding_permission(
    module: Literal["events", "tasks"],
    permission: Literal["VIEW", "MANAGE"],
):
    def dependency(
        wedding_id: UUID,
        current_user: CurrentUser,
    ) -> Principal:
        authorize_wedding_access(
            user_id=current_user.user_id,
            wedding_id=wedding_id,
            module=module,
            permission=permission,
        )

        return current_user

    return dependency


EventsView = Annotated[
    Principal,
    Depends(require_wedding_permission("events", "VIEW")),
]

EventsManage = Annotated[
    Principal,
    Depends(require_wedding_permission("events", "MANAGE")),
]

TasksView = Annotated[
    Principal,
    Depends(require_wedding_permission("tasks", "VIEW")),
]

TasksManage = Annotated[
    Principal,
    Depends(require_wedding_permission("tasks", "MANAGE")),
]

from typing import Annotated

from fastapi import Depends, Header, Request

from app.core.authentication import Principal, verify_identity
from app.core.errors import ApiError


def get_current_user(request: Request) -> Principal:
    return verify_identity(request.headers.get("Authorization", ""))


def get_idempotency_key(
    value: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> str:
    if (
        value is None
        or not 1 <= len(value) <= 200
        or any(ord(character) < 33 or ord(character) > 126 for character in value)
    ):
        raise ApiError(
            422,
            "IDEMPOTENCY_KEY_REQUIRED",
            "Provide a valid Idempotency-Key header.",
        )

    return value


CurrentUser = Annotated[Principal, Depends(get_current_user)]
IdempotencyKey = Annotated[str, Depends(get_idempotency_key)]
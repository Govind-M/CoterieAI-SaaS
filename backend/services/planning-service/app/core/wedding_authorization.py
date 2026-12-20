import ipaddress
from urllib.parse import urlsplit
from uuid import UUID

import httpx

from app.core.errors import ApiError
from app.core.settings import Settings, get_settings


def get_wedding_authorization_endpoint(
    settings: Settings,
    wedding_id: UUID,
) -> str:
    try:
        parsed = urlsplit(settings.wedding_service_url)
        is_local = parsed.hostname == "localhost"

        if not is_local:
            try:
                is_local = ipaddress.ip_address(
                    parsed.hostname or ""
                ).is_loopback
            except ValueError:
                pass

        local_http_allowed = (
            settings.environment == "development"
            and settings.allow_insecure_local_wedding_authorization_calls
            and is_local
            and parsed.scheme == "http"
        )

        if (
            not parsed.netloc
            or parsed.username
            or parsed.password
            or parsed.query
            or parsed.fragment
            or parsed.path not in ("", "/")
            or (parsed.scheme != "https" and not local_http_allowed)
        ):
            raise ValueError()

        return (
            f"{settings.wedding_service_url.rstrip('/')}"
            f"/internal/v1/weddings/{wedding_id}"
            "/planning-authorization"
        )
    except (AttributeError, TypeError, ValueError):
        raise ApiError(
            503,
            "WEDDING_AUTHORIZATION_UNAVAILABLE",
            "Wedding authorization is not configured safely.",
        ) from None


def authorize_wedding_access(
    user_id: UUID,
    wedding_id: UUID,
    module: str,
    permission: str,
    assignee_user_ids: list[UUID] | None = None,
) -> None:
    settings = get_settings()

    if settings.wedding_authorization_token is None:
        raise ApiError(
            503,
            "WEDDING_AUTHORIZATION_UNAVAILABLE",
            "Wedding authorization is not configured.",
        )

    raw_service_token = (
        settings.wedding_authorization_token.get_secret_value()
    )

    if not 43 <= len(raw_service_token) <= 512:
        raise ApiError(
            503,
            "WEDDING_AUTHORIZATION_UNAVAILABLE",
            "Wedding authorization is not configured.",
        )

    endpoint = get_wedding_authorization_endpoint(
        settings,
        wedding_id,
    )

    try:
        with httpx.Client(
            timeout=settings.wedding_authorization_timeout_seconds,
            follow_redirects=False,
            trust_env=False,
        ) as client:
            response = client.post(
                endpoint,
                headers={
                    "Authorization": f"Bearer {raw_service_token}",
                    "Accept": "application/json",
                },
                json={
                    "organiser_user_id": str(user_id),
                    "module": module,
                    "permission": permission,
                    "assignee_user_ids": [str(value) for value in assignee_user_ids or []],
                },
            )

        if response.status_code == 404:
            raise ApiError(
                404,
                "WORKSPACE_NOT_FOUND",
                "Wedding workspace was not found.",
            )

        if response.status_code == 403:
            raise ApiError(
                403,
                "PLANNING_PERMISSION_DENIED",
                "You do not have permission for this planning action.",
            )

        if response.status_code == 422:
            payload = response.json()
            if payload.get("error", {}).get("code") == "INVALID_ASSIGNEES":
                raise ApiError(
                    422,
                    "INVALID_ASSIGNEES",
                    "One or more selected organisers cannot be assigned to this task.",
                )
            raise ValueError()

        if response.status_code != 200:
            raise ValueError()

        payload = response.json()
        data = payload["data"]

        expected = {
            "wedding_id": str(wedding_id),
            "organiser_user_id": str(user_id),
            "module": module,
            "permission": permission,
            "authorised": True,
        }

        if payload.get("success") is not True or data != expected:
            raise ValueError()
    except ApiError:
        raise
    except Exception:
        raise ApiError(
            503,
            "WEDDING_AUTHORIZATION_UNAVAILABLE",
            "Wedding authorization is unavailable.",
        ) from None

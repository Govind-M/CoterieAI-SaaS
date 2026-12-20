import ipaddress
from urllib.parse import urlsplit
from uuid import UUID

import httpx

from app.core.errors import ApiError
from app.core.settings import Settings, get_settings


def authorization_endpoint(settings: Settings, wedding_id: UUID) -> str:
    try:
        parsed = urlsplit(settings.wedding_service_url)
        is_local = parsed.hostname == "localhost"
        if not is_local:
            try:
                is_local = ipaddress.ip_address(parsed.hostname or "").is_loopback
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

        return f"{settings.wedding_service_url.rstrip('/')}/internal/v1/weddings/{wedding_id}/guest-authorization"
    except (AttributeError, TypeError, ValueError):
        raise ApiError(
            503,
            "WEDDING_AUTHORIZATION_UNAVAILABLE",
            "Wedding authorization is not configured safely.",
        ) from None


def authorize_guest_access(user_id: UUID, wedding_id: UUID, permission: str) -> None:
    settings = get_settings()
    if settings.wedding_authorization_token is None:
        raise ApiError(503, "WEDDING_AUTHORIZATION_UNAVAILABLE", "Wedding authorization is not configured.")

    token = settings.wedding_authorization_token.get_secret_value()
    if not 43 <= len(token) <= 512:
        raise ApiError(503, "WEDDING_AUTHORIZATION_UNAVAILABLE", "Wedding authorization is not configured.")

    try:
        with httpx.Client(
            timeout=settings.wedding_authorization_timeout_seconds,
            follow_redirects=False,
            trust_env=False,
        ) as client:
            response = client.post(
                authorization_endpoint(settings, wedding_id),
                headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
                json={
                    "organiser_user_id": str(user_id),
                    "permission": permission,
                },
            )

        if response.status_code == 404:
            raise ApiError(404, "WORKSPACE_NOT_FOUND", "Wedding workspace was not found.")
        if response.status_code == 403:
            raise ApiError(403, "GUEST_PERMISSION_DENIED", "Guests permission is required.")
        if response.status_code != 200:
            raise ValueError()

        data = response.json()["data"]
        expected = {
            "wedding_id": str(wedding_id),
            "organiser_user_id": str(user_id),
            "module": "guests",
            "permission": permission,
            "authorised": True,
        }
        if data != expected:
            raise ValueError()
    except ApiError:
        raise
    except Exception:
        raise ApiError(
            503,
            "WEDDING_AUTHORIZATION_UNAVAILABLE",
            "Wedding authorization is unavailable.",
        ) from None


def get_guest_invitation_context(wedding_id: UUID) -> dict:
    settings = get_settings()
    if settings.wedding_authorization_token is None:
        raise ApiError(503, "WEDDING_CONTEXT_UNAVAILABLE", "Wedding context is not configured.")

    token = settings.wedding_authorization_token.get_secret_value()
    if not 43 <= len(token) <= 512:
        raise ApiError(503, "WEDDING_CONTEXT_UNAVAILABLE", "Wedding context is not configured.")

    try:
        endpoint = authorization_endpoint(settings, wedding_id).replace(
            "/guest-authorization", "/guest-invitation-context"
        )
        with httpx.Client(
            timeout=settings.wedding_authorization_timeout_seconds,
            follow_redirects=False,
            trust_env=False,
        ) as client:
            response = client.get(
                endpoint,
                headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
            )
        if response.status_code == 404:
            raise ApiError(404, "WORKSPACE_NOT_FOUND", "Wedding workspace was not found.")
        if response.status_code != 200:
            raise ValueError()
        data = response.json()["data"]
        required = {"wedding_id", "wedding_title", "bride_name", "groom_name", "welcome_message", "timezone", "rsvp_submissions_open"}
        if set(data) != required or data["wedding_id"] != str(wedding_id) or not all(isinstance(data[name], str) for name in ("wedding_title", "bride_name", "groom_name", "timezone")) or data["welcome_message"] is not None and not isinstance(data["welcome_message"], str) or not isinstance(data["rsvp_submissions_open"], bool):
            raise ValueError()
        return data
    except ApiError:
        raise
    except Exception:
        raise ApiError(503, "WEDDING_CONTEXT_UNAVAILABLE", "Wedding context is unavailable.") from None

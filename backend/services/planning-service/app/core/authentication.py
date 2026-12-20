import ipaddress
from dataclasses import dataclass
from urllib.parse import urlsplit
from uuid import UUID

import httpx

from app.core.errors import ApiError
from app.core.settings import Settings, get_settings


@dataclass(frozen=True)
class Principal:
    user_id: UUID
    email: str


def get_identity_endpoint(settings: Settings) -> str:
    try:
        parsed = urlsplit(settings.identity_service_url)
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
            and settings.allow_insecure_local_identity_calls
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
            settings.identity_service_url.rstrip("/")
            + "/api/v1/auth/me"
        )
    except (AttributeError, TypeError, ValueError):
        raise ApiError(
            503,
            "AUTHENTICATION_UNAVAILABLE",
            "Identity verification is not configured safely.",
        ) from None


def verify_identity(access_header: str) -> Principal:
    scheme, _, access_token = access_header.partition(" ")

    if (
        scheme.lower() != "bearer"
        or not access_token
        or len(access_token) > 8192
        or any(character.isspace() for character in access_token)
    ):
        raise ApiError(
            401,
            "NOT_AUTHENTICATED",
            "Authentication is required.",
        )

    settings = get_settings()
    endpoint = get_identity_endpoint(settings)

    try:
        with httpx.Client(
            timeout=settings.identity_timeout_seconds,
            follow_redirects=False,
            trust_env=False,
        ) as client:
            response = client.get(
                endpoint,
                headers={
                    "Authorization": f"Bearer {access_token}",
                    "Accept": "application/json",
                },
            )

        if response.status_code == 401:
            raise ApiError(
                401,
                "NOT_AUTHENTICATED",
                "Authentication is required.",
            )

        if response.status_code == 403:
            raise ApiError(
                403,
                "ACCESS_DENIED",
                "Identity access was denied.",
            )

        if response.status_code != 200:
            raise ValueError()

        payload = response.json()
        user = payload["data"]["user"]

        user_id = UUID(user["id"])
        email = str(user["email"]).strip().lower()

        if (
            user["account_status"] != "ACTIVE"
            or user["is_email_verified"] is not True
            or not email
        ):
            raise ApiError(
                403,
                "VERIFIED_ACCOUNT_REQUIRED",
                "An active, verified account is required.",
            )

        return Principal(
            user_id=user_id,
            email=email,
        )
    except ApiError:
        raise
    except Exception:
        raise ApiError(
            503,
            "AUTHENTICATION_UNAVAILABLE",
            "Identity verification is unavailable.",
        ) from None
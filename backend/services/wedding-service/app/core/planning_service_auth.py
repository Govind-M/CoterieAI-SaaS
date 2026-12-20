import hashlib
import hmac
import ipaddress
import re

from fastapi import Request

from app.core.errors import ApiError
from app.core.settings import get_settings


def is_local_request(request: Request) -> bool:
    host = request.client.host if request.client else ""

    if host == "localhost":
        return True

    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def verify_planning_service(request: Request) -> None:
    settings = get_settings()

    if not settings.planning_authorization_enabled:
        raise ApiError(
            503,
            "PLANNING_AUTHORIZATION_UNAVAILABLE",
            "Planning authorization is unavailable.",
        )

    local_http_allowed = (
        settings.environment.lower() == "development"
        and settings.allow_insecure_local_planning_authorization_calls
        and request.url.scheme == "http"
        and is_local_request(request)
    )

    if request.url.scheme != "https" and not local_http_allowed:
        raise ApiError(
            403,
            "SERVICE_TLS_REQUIRED",
            "HTTPS is required for internal service authorization.",
        )

    current_hash = settings.planning_authorization_token_sha256
    previous_hash = settings.planning_authorization_previous_token_sha256

    if current_hash is None:
        raise ApiError(
            503,
            "PLANNING_AUTHORIZATION_UNAVAILABLE",
            "Planning authorization is unavailable.",
        )

    authorization = request.headers.get("Authorization", "")
    scheme, _, raw_token = authorization.partition(" ")

    if (
        scheme.lower() != "bearer"
        or not re.fullmatch(r"[!-~]{43,512}", raw_token)
    ):
        raise ApiError(
            401,
            "SERVICE_AUTH_INVALID",
            "Valid service authentication is required.",
        )

    token_hash = hashlib.sha256(
        raw_token.encode("utf-8")
    ).hexdigest()

    accepted_hashes = [current_hash.get_secret_value()]

    if previous_hash is not None:
        accepted_hashes.append(previous_hash.get_secret_value())

    if not all(
        re.fullmatch(r"[0-9a-f]{64}", value)
        for value in accepted_hashes
    ):
        raise ApiError(
            503,
            "PLANNING_AUTHORIZATION_UNAVAILABLE",
            "Planning authorization is unavailable.",
        )

    is_valid = False

    for allowed_hash in accepted_hashes:
        is_valid |= hmac.compare_digest(token_hash, allowed_hash)

    if not is_valid:
        raise ApiError(
            401,
            "SERVICE_AUTH_INVALID",
            "Valid service authentication is required.",
        )
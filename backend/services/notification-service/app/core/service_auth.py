import hashlib
import hmac
import re
from dataclasses import dataclass

from fastapi.responses import JSONResponse

from app.core.settings import get_settings


@dataclass(frozen=True)
class Caller:
    name: str

    def permits(self, template_key: str) -> bool:
        permissions = {
            "identity": {
                "EMAIL_VERIFICATION",
                "PASSWORD_RESET",
            },
            "wedding": {
                "ORGANISER_INVITATION",
            },
            "guest": {
                "GUEST_INVITATION",
                "RSVP_CONFIRMATION",
            },
        }
        return template_key in permissions.get(self.name, set())


class ServiceAuthenticationError(Exception):
    def __init__(self, status_code: int, code: str, message: str):
        self.status_code = status_code
        self.code = code
        self.message = message


def authenticate(scope: dict) -> Caller:
    settings = get_settings()

    client = scope.get("client")
    client_host = client[0] if client else None
    is_local_development = (
        settings.environment.strip().lower() == "development"
        and settings.allow_insecure_local_service_calls
        and client_host in {"127.0.0.1", "::1"}
    )

    if scope.get("scheme") != "https" and not is_local_development:
        raise ServiceAuthenticationError(
            403,
            "SERVICE_TLS_REQUIRED",
            "HTTPS is required for service authentication.",
        )

    service_secrets = {
        "identity": (
            settings.identity_token_sha256,
            settings.identity_previous_token_sha256,
        ),
        "wedding": (
            settings.wedding_token_sha256,
            settings.wedding_previous_token_sha256,
        ),
        "guest": (
            settings.guest_token_sha256,
            settings.guest_previous_token_sha256,
        ),
    }

    keyrings: dict[str, list[str]] = {}
    for service_name, (current, previous) in service_secrets.items():
        if current is None and previous is None:
            continue

        if current is None:
            raise ServiceAuthenticationError(
                503,
                "SERVICE_AUTH_UNAVAILABLE",
                "Service authentication is unavailable.",
            )

        digests = [current.get_secret_value()]
        if previous is not None:
            digests.append(previous.get_secret_value())

        if (
            any(
                not re.fullmatch(r"[0-9a-f]{64}", digest)
                for digest in digests
            )
            or len(set(digests)) != len(digests)
        ):
            raise ServiceAuthenticationError(
                503,
                "SERVICE_AUTH_UNAVAILABLE",
                "Service authentication is unavailable.",
            )

        keyrings[service_name] = digests

    if not keyrings:
        raise ServiceAuthenticationError(
            503,
            "SERVICE_AUTH_UNAVAILABLE",
            "Service authentication is unavailable.",
        )

    headers = [
        value
        for key, value in scope.get("headers", [])
        if key.lower() == b"authorization"
    ]

    try:
        if len(headers) != 1:
            raise ValueError()

        scheme, _, token = headers[0].decode("ascii").partition(" ")

        if scheme.lower() != "bearer":
            raise ValueError()

        if not re.fullmatch(r"[!-~]{43,512}", token):
            raise ValueError()
    except (ValueError, UnicodeError):
        raise ServiceAuthenticationError(
            401,
            "SERVICE_AUTH_INVALID",
            "Service authentication is required.",
        )

    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()

    for service_name, digests in keyrings.items():
        if any(hmac.compare_digest(token_hash, digest) for digest in digests):
            return Caller(service_name)

    raise ServiceAuthenticationError(
        401,
        "SERVICE_AUTH_INVALID",
        "Service authentication is required.",
    )


class InternalServiceAuth:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if (
            scope["type"] != "http"
            or not scope["path"].startswith("/internal/")
        ):
            await self.app(scope, receive, send)
            return

        try:
            caller = authenticate(scope)
            scope.setdefault("state", {})["caller"] = caller

            body_parts = []
            total_size = 0

            while True:
                message = await receive()

                if message["type"] == "http.disconnect":
                    return

                body = message.get("body", b"")
                total_size += len(body)

                if total_size > 16384:
                    raise ServiceAuthenticationError(
                        413,
                        "BODY_TOO_LARGE",
                        "Internal request body exceeds 16 KiB.",
                    )

                body_parts.append(body)

                if not message.get("more_body", False):
                    break

        except ServiceAuthenticationError as error:
            response = JSONResponse(
                status_code=error.status_code,
                content={
                    "detail": {
                        "code": error.code,
                        "message": error.message,
                    }
                },
                headers={
                    "Cache-Control": "no-store",
                    "Referrer-Policy": "no-referrer",
                    "X-Content-Type-Options": "nosniff",
                },
            )
            await response(scope, receive, send)
            return

        sent = False

        async def replay():
            nonlocal sent

            if not sent:
                sent = True
                return {
                    "type": "http.request",
                    "body": b"".join(body_parts),
                    "more_body": False,
                }

            return await receive()

        await self.app(scope, replay, send)


def require_template_permission(
    principal: ServicePrincipal,
    template_key: str,
) -> None:
    allowed_templates = {
        "identity": {"EMAIL_VERIFICATION", "PASSWORD_RESET"},
        "wedding": {"ORGANISER_INVITATION"},
    }

    if template_key not in allowed_templates.get(principal.service_name, set()):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This service is not allowed to create that notification type.",
        )

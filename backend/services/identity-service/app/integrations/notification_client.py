import json
from urllib.parse import urlsplit
from uuid import UUID

import httpx

from app.config import get_settings


def notification_service_is_allowed() -> bool:
    settings = get_settings()

    if (
        settings.notification_service_url is None
        or settings.notification_service_token is None
    ):
        return False

    try:
        url = urlsplit(settings.notification_service_url)
    except ValueError:
        return False

    if (
        url.username
        or url.password
        or url.path not in {"", "/"}
        or url.query
        or url.fragment
    ):
        return False

    if url.scheme == "https" and url.netloc:
        return True

    return (
        url.scheme == "http"
        and url.hostname in {"127.0.0.1", "localhost", "::1"}
        and settings.environment.strip().lower() == "development"
        and settings.allow_insecure_local_notification_calls
    )


def enqueue_verification_email(
    recipient_email: str,
    user_id: UUID,
    operation_id: UUID,
) -> str | None:
    settings = get_settings()

    if not notification_service_is_allowed():
        return None

    token = settings.notification_service_token

    if token is None:
        return None

    idempotency_key = (
        f"identity:email:v2:EMAIL_VERIFICATION:{operation_id}"
    )

    body = {
        "recipient_email": recipient_email,
        "template_key": "EMAIL_VERIFICATION",
        "template_data": {
            "operation_id": str(operation_id),
            "user_id": str(user_id),
        },
        "idempotency_key": idempotency_key,
    }

    try:
        with httpx.Client(
            timeout=settings.notification_timeout_seconds,
            follow_redirects=False,
            trust_env=False,
        ) as client:
            response = client.post(
                f"{settings.notification_service_url.rstrip('/')}"
                "/internal/notifications/email-jobs",
                content=json.dumps(
                    body,
                    separators=(",", ":"),
                ).encode("utf-8"),
                headers={
                    "Authorization": (
                        f"Bearer {token.get_secret_value()}"
                    ),
                    "Idempotency-Key": idempotency_key,
                    "Content-Type": "application/json",
                },
            )

        if response.status_code not in {200, 201}:
            return None

        data = response.json()
        return str(UUID(str(data["job_id"])))
    except Exception:
        return None
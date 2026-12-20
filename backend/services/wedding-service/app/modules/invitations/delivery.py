from typing import Any

import httpx

from app.core.settings import get_settings


class NotificationDeliveryError(Exception):
    pass


class NotificationClient:
    def __init__(self):
        self.settings = get_settings()

    def create_organiser_invitation_email_job(
        self,
        *,
        operation_id: str,
        invitation_id: str,
        wedding_id: str,
        recipient_email: str,
    ) -> dict[str, Any]:
        if not self.settings.invitation_delivery_enabled:
            raise NotificationDeliveryError(
                "Invitation delivery is disabled."
            )

        if not self.settings.notification_service_url:
            raise NotificationDeliveryError(
                "NOTIFICATION_SERVICE_URL is not configured."
            )

        if not self.settings.notification_service_token:
            raise NotificationDeliveryError(
                "NOTIFICATION_SERVICE_TOKEN is not configured."
            )

        job_key = f"wedding:organiser-invitation:v1:{operation_id}"

        request_data = {
            "template_key": "ORGANISER_INVITATION",
            "recipient_email": recipient_email,
            "idempotency_key": job_key,
            "template_data": {
                "operation_id": operation_id,
                "invitation_id": invitation_id,
                "wedding_id": wedding_id,
            },
        }

        try:
            response = httpx.post(
                (
                    f"{self.settings.notification_service_url.rstrip('/')}"
                    "/internal/notifications/email-jobs"
                ),
                json=request_data,
                headers={
                    "Authorization": (
                        "Bearer "
                        + self.settings.notification_service_token.get_secret_value()
                    ),
                    "Idempotency-Key": job_key,
                    "Accept": "application/json",
                },
                timeout=self.settings.notification_service_timeout_seconds,
            )
        except httpx.HTTPError as error:
            raise NotificationDeliveryError(
                "Notification Service could not be reached."
            ) from error

        if response.status_code not in {200, 201, 202}:
            raise NotificationDeliveryError(
                "Notification Service rejected the invitation email job."
            )

        try:
            return response.json()
        except ValueError as error:
            raise NotificationDeliveryError(
                "Notification Service returned an invalid response."
            ) from error

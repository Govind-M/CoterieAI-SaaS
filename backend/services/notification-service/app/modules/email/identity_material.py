from urllib.parse import urlsplit

import httpx

from app.core.settings import get_settings


class MaterialError(Exception):
    def __init__(self, retryable: bool, code: str):
        self.retryable = retryable
        self.code = code


class IdentityMaterialClient:
    def __init__(self):
        self.settings = get_settings()

    def validate_configuration(self) -> None:
        url = urlsplit(self.settings.identity_material_url or "")

        if not self.settings.identity_material_enabled:
            raise MaterialError(False, "MATERIAL_DISABLED")

        if not self.settings.identity_material_token:
            raise MaterialError(False, "MATERIAL_TOKEN_MISSING")

        valid_https = url.scheme == "https" and bool(url.netloc)

        valid_local_http = (
            self.settings.environment.lower() == "development"
            and self.settings.allow_insecure_local_material_calls
            and url.scheme == "http"
            and url.hostname in {"127.0.0.1", "localhost", "::1"}
        )

        if not valid_https and not valid_local_http:
            raise MaterialError(False, "MATERIAL_URL_INVALID")

    def resolve(
        self,
        template_key: str,
        operation_id: str,
        user_id: str,
        recipient_email: str,
    ) -> dict:
        self.validate_configuration()

        request_data = {
            "template_key": template_key,
            "operation_id": operation_id,
            "user_id": user_id,
            "recipient_email": recipient_email,
        }

        try:
            response = httpx.post(
                f"{self.settings.identity_material_url.rstrip('/')}/internal/v1/notification-material",
                json=request_data,
                headers={
                    "Authorization": (
                        "Bearer "
                        + self.settings.identity_material_token.get_secret_value()
                    ),
                },
                timeout=self.settings.identity_material_timeout_seconds,
                follow_redirects=False,
            )
        except httpx.TimeoutException:
            raise MaterialError(True, "MATERIAL_TIMEOUT") from None
        except httpx.RequestError:
            raise MaterialError(True, "MATERIAL_UNAVAILABLE") from None

        if response.status_code == 404:
            raise MaterialError(False, "MATERIAL_INELIGIBLE")

        if response.status_code != 200:
            raise MaterialError(True, "MATERIAL_UNAVAILABLE")

        try:
            data = response.json()
        except ValueError:
            raise MaterialError(True, "MATERIAL_RESPONSE_INVALID") from None

        required_fields = {
            "template_key",
            "operation_id",
            "user_id",
            "recipient_email",
            "full_name",
            "action_url",
        }

        if set(data) != required_fields:
            raise MaterialError(True, "MATERIAL_RESPONSE_INVALID")

        if (
            data["template_key"] != template_key
            or data["operation_id"] != operation_id
            or data["user_id"] != user_id
            or data["recipient_email"] != recipient_email
        ):
            raise MaterialError(True, "MATERIAL_SCOPE_INVALID")

        return data
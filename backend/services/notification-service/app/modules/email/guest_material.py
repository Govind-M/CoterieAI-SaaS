from datetime import datetime
from typing import Any

import httpx

from app.core.settings import get_settings


class GuestMaterialError(Exception):
    def __init__(self, retryable: bool):
        self.retryable = retryable


class GuestMaterialClient:
    def __init__(self):
        self.settings = get_settings()

    def get_material(self, *, template_key: str, operation_id: str, invitation_id: str, wedding_id: str, household_id: str, recipient_email: str, job_key: str) -> dict[str, Any]:
        if not self.settings.guest_material_enabled or not self.settings.guest_material_url or not self.settings.guest_material_token:
            raise GuestMaterialError(True)
        try:
            response = httpx.post(
                f"{self.settings.guest_material_url.rstrip('/')}/internal/v1/guest-invitation-material",
                json={"template_key": template_key, "operation_id": operation_id, "invitation_id": invitation_id, "wedding_id": wedding_id, "household_id": household_id, "recipient_email": recipient_email, "job_key": job_key},
                headers={"Authorization": f"Bearer {self.settings.guest_material_token.get_secret_value()}"},
                timeout=self.settings.guest_material_timeout_seconds,
                follow_redirects=False,
                trust_env=False,
            )
        except httpx.HTTPError as error:
            raise GuestMaterialError(True) from error
        if response.status_code == 404:
            raise GuestMaterialError(False)
        if response.status_code != 200:
            raise GuestMaterialError(True)
        try:
            material = response.json()
            if template_key == "GUEST_INVITATION":
                required = {"template_key", "operation_id", "invitation_id", "wedding_id", "household_id", "recipient_email", "contact_name", "wedding_title", "expires_at", "action_url"}
                datetime.fromisoformat(material["expires_at"].replace("Z", "+00:00"))
            else:
                required = {"template_key", "recipient_email", "contact_name", "wedding_title", "response_status", "attendee_count", "responded_at"}
                datetime.fromisoformat(material["responded_at"].replace("Z", "+00:00"))
            if required - material.keys() or material["template_key"] != template_key:
                raise ValueError()
            return material
        except (TypeError, ValueError) as error:
            raise GuestMaterialError(False) from error

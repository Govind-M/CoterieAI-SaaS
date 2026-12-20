from datetime import datetime
from typing import Any

import httpx

from app.core.settings import get_settings


class WeddingMaterialError(Exception):
    pass


class WeddingMaterialClient:
    def __init__(self):
        self.settings = get_settings()

    def get_organiser_invitation_material(
        self,
        *,
        operation_id: str,
        invitation_id: str,
        wedding_id: str,
        recipient_email: str,
        job_key: str,
    ) -> dict[str, Any]:
        if not self.settings.wedding_material_enabled:
            raise WeddingMaterialError(
                "Wedding invitation material is disabled."
            )

        if not self.settings.wedding_material_url:
            raise WeddingMaterialError(
                "WEDDING_MATERIAL_URL is not configured."
            )

        if not self.settings.wedding_material_token:
            raise WeddingMaterialError(
                "WEDDING_MATERIAL_TOKEN is not configured."
            )

        request_data = {
            "template_key": "ORGANISER_INVITATION",
            "operation_id": operation_id,
            "invitation_id": invitation_id,
            "wedding_id": wedding_id,
            "recipient_email": recipient_email,
            "job_key": job_key,
        }

        try:
            response = httpx.post(
                (
                    f"{self.settings.wedding_material_url.rstrip('/')}"
                    "/internal/v1/organiser-invitation-material"
                ),
                json=request_data,
                headers={
                    "Authorization": (
                        "Bearer "
                        + self.settings.wedding_material_token.get_secret_value()
                    )
                },
                timeout=self.settings.wedding_material_timeout_seconds,
            )
        except httpx.HTTPError as error:
            raise WeddingMaterialError(
                "Wedding Service could not be reached."
            ) from error

        if response.status_code != 200:
            raise WeddingMaterialError(
                "Wedding Service rejected organiser invitation material."
            )

        try:
            material = response.json()
        except ValueError as error:
            raise WeddingMaterialError(
                "Wedding Service returned invalid invitation material."
            ) from error

        required_fields = {
            "template_key",
            "operation_id",
            "invitation_id",
            "wedding_id",
            "recipient_email",
            "wedding_title",
            "intended_role",
            "expires_at",
            "action_url",
        }

        missing_fields = required_fields - material.keys()
        if missing_fields:
            raise WeddingMaterialError(
                "Wedding Service returned incomplete invitation material."
            )

        if material["template_key"] != "ORGANISER_INVITATION":
            raise WeddingMaterialError(
                "Wedding Service returned the wrong material type."
            )

        if material["operation_id"] != operation_id:
            raise WeddingMaterialError(
                "Wedding Service returned material for the wrong operation."
            )

        if material["invitation_id"] != invitation_id:
            raise WeddingMaterialError(
                "Wedding Service returned material for the wrong invitation."
            )

        if material["wedding_id"] != wedding_id:
            raise WeddingMaterialError(
                "Wedding Service returned material for the wrong wedding."
            )

        if material["recipient_email"].casefold() != recipient_email.casefold():
            raise WeddingMaterialError(
                "Wedding Service returned material for the wrong recipient."
            )

        try:
            datetime.fromisoformat(
                material["expires_at"].replace("Z", "+00:00")
            )
        except (TypeError, ValueError) as error:
            raise WeddingMaterialError(
                "Wedding Service returned an invalid expiry date."
            ) from error

        return material
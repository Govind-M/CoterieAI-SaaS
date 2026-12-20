import hashlib
import hmac
import re
from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy.orm import Session

from app.core.settings import get_settings
from app.database import get_db
from app.models import IdempotencyRecord, OrganiserInvitation, Wedding
from app.modules.invitations.tokens import (
    derive_invitation_token,
    invitation_token_hash,
)


router = APIRouter()


class InvitationMaterialRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    template_key: str
    operation_id: UUID
    invitation_id: UUID
    wedding_id: UUID
    recipient_email: str = Field(min_length=3, max_length=255)
    job_key: str = Field(min_length=1, max_length=200)

    @field_validator("recipient_email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower()


def is_local_request(request: Request) -> bool:
    host = request.client.host if request.client else ""
    return host in {"127.0.0.1", "::1", "localhost"}


def validate_material_auth(request: Request) -> None:
    settings = get_settings()

    if not settings.invitation_material_enabled:
        raise HTTPException(
            status_code=503,
            detail="Invitation material service unavailable.",
        )

    is_local_http = (
        settings.environment.lower() == "development"
        and settings.allow_insecure_local_material_calls
        and request.url.scheme == "http"
        and is_local_request(request)
    )

    if request.url.scheme != "https" and not is_local_http:
        raise HTTPException(
            status_code=403,
            detail="HTTPS is required.",
        )

    if not settings.invitation_material_token_sha256:
        raise HTTPException(
            status_code=503,
            detail="Invitation material service unavailable.",
        )

    authorization = request.headers.get("authorization", "")

    if not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=401,
            detail="Unauthorized.",
        )

    raw_token = authorization.removeprefix("Bearer ").strip()

    if not re.fullmatch(r"[!-~]{43,512}", raw_token):
        raise HTTPException(
            status_code=401,
            detail="Unauthorized.",
        )

    token_hash = hashlib.sha256(
        raw_token.encode("utf-8")
    ).hexdigest()

    allowed_hashes = [
        settings.invitation_material_token_sha256.get_secret_value()
    ]

    if settings.invitation_material_previous_token_sha256:
        allowed_hashes.append(
            settings.invitation_material_previous_token_sha256.get_secret_value()
        )

    if not any(
        hmac.compare_digest(token_hash, allowed_hash)
        for allowed_hash in allowed_hashes
    ):
        raise HTTPException(
            status_code=401,
            detail="Unauthorized.",
        )


def material_not_found() -> HTTPException:
    return HTTPException(
        status_code=404,
        detail="Invitation material not found.",
    )


def expected_job_key(operation_id: UUID) -> str:
    return (
        "wedding:organiser-invitation:v1:"
        f"{operation_id}"
    )


@router.post("/internal/v1/organiser-invitation-material")
def get_organiser_invitation_material(
    data: InvitationMaterialRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> dict:
    validate_material_auth(request)

    if data.template_key != "ORGANISER_INVITATION":
        raise material_not_found()

    if data.job_key != expected_job_key(data.operation_id):
        raise material_not_found()

    record = db.get(IdempotencyRecord, data.operation_id)

    if (
        record is None
        or record.operation
        not in {
            "ORGANISER_INVITATION_CREATE",
            "ORGANISER_INVITATION_RESEND",
        }
        or record.wedding_id != data.wedding_id
    ):
        raise material_not_found()

    snapshot = record.response_payload.get("delivery")

    if not isinstance(snapshot, dict):
        raise material_not_found()

    required_snapshot = {
        "version",
        "operation_id",
        "invitation_id",
        "wedding_id",
        "recipient_email",
        "intended_role",
        "expires_at",
        "key_id",
    }

    if set(snapshot) != required_snapshot:
        raise material_not_found()

    if (
        snapshot["operation_id"] != str(data.operation_id)
        or snapshot["invitation_id"] != str(data.invitation_id)
        or snapshot["wedding_id"] != str(data.wedding_id)
        or snapshot["recipient_email"] != data.recipient_email
    ):
        raise material_not_found()

    invitation = db.get(OrganiserInvitation, data.invitation_id)

    if (
        invitation is None
        or invitation.wedding_id != data.wedding_id
        or invitation.email != data.recipient_email
        or invitation.status != "PENDING"
    ):
        raise material_not_found()

    wedding = db.get(Wedding, data.wedding_id)

    if (
        wedding is None
        or wedding.status != "ACTIVE"
        or wedding.deleted_at is not None
    ):
        raise material_not_found()

    try:
        expires_at = datetime.fromisoformat(
            snapshot["expires_at"]
        ).astimezone(timezone.utc)
    except (TypeError, ValueError):
        raise material_not_found() from None

    if invitation.expires_at != expires_at:
        raise material_not_found()

    if expires_at <= datetime.now(timezone.utc):
        raise material_not_found()

    try:
        raw_token = derive_invitation_token(
            operation_id=data.operation_id,
            invitation_id=invitation.id,
            wedding_id=invitation.wedding_id,
            recipient_email=invitation.email,
            expires_at=expires_at,
            key_id=snapshot["key_id"],
        )
    except ValueError:
        raise HTTPException(
            status_code=503,
            detail="Invitation material unavailable.",
        ) from None

    if not hmac.compare_digest(
        invitation_token_hash(raw_token),
        invitation.invitation_token_hash,
    ):
        raise material_not_found()

    title = (
        f"{wedding.bride_name} & "
        f"{wedding.groom_name}'s Wedding"
    )

    return {
        "template_key": "ORGANISER_INVITATION",
        "operation_id": str(data.operation_id),
        "invitation_id": str(invitation.id),
        "wedding_id": str(wedding.id),
        "recipient_email": invitation.email,
        "wedding_title": title,
        "intended_role": invitation.intended_role,
        "expires_at": invitation.expires_at.isoformat(),
        "action_url": (
            f"{get_settings().frontend_origin.rstrip('/')}"
            f"/#/organiser-invitations/accept"
            f"?token={raw_token}"
        ),
    }
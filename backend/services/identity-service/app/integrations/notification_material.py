import hashlib
import hmac
from datetime import datetime, timezone
from urllib.parse import quote
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, EmailStr
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import EmailVerificationToken, User
from app.security import derive_verification_token


router = APIRouter()


class NotificationMaterialRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    template_key: str
    operation_id: UUID
    user_id: UUID
    recipient_email: EmailStr


def is_local_request(request: Request) -> bool:
    host = request.client.host if request.client else ""

    return host in {"127.0.0.1", "::1", "localhost"}


def validate_material_auth(request: Request) -> None:
    settings = get_settings()

    if not settings.notification_material_enabled:
        raise HTTPException(status_code=503, detail="Material service unavailable.")

    is_local_http = (
        settings.environment.lower() == "development"
        and settings.allow_insecure_local_material_calls
        and request.url.scheme == "http"
        and is_local_request(request)
    )

    if request.url.scheme != "https" and not is_local_http:
        raise HTTPException(status_code=403, detail="HTTPS is required.")

    if not settings.notification_material_token_sha256:
        raise HTTPException(status_code=503, detail="Material service unavailable.")

    authorization = request.headers.get("authorization", "")

    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Unauthorized.")

    raw_token = authorization.removeprefix("Bearer ").strip()

    if not raw_token:
        raise HTTPException(status_code=401, detail="Unauthorized.")

    received_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()

    permitted_hashes = [
        settings.notification_material_token_sha256.get_secret_value()
    ]

    if settings.notification_material_previous_token_sha256:
        permitted_hashes.append(
            settings.notification_material_previous_token_sha256.get_secret_value()
        )

    valid = any(
        hmac.compare_digest(received_hash, permitted_hash)
        for permitted_hash in permitted_hashes
    )

    if not valid:
        raise HTTPException(status_code=401, detail="Unauthorized.")


@router.post("/internal/v1/notification-material")
def get_notification_material(
    data: NotificationMaterialRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    validate_material_auth(request)

    if data.template_key != "EMAIL_VERIFICATION":
        raise HTTPException(status_code=404, detail="Material not found.")

    token = db.get(EmailVerificationToken, data.operation_id)

    if token is None:
        raise HTTPException(status_code=404, detail="Material not found.")

    if token.user_id != data.user_id:
        raise HTTPException(status_code=404, detail="Material not found.")

    if token.used_at is not None or token.revoked_at is not None:
        raise HTTPException(status_code=404, detail="Material not found.")

    if token.expires_at <= datetime.now(timezone.utc):
        raise HTTPException(status_code=404, detail="Material not found.")

    if not token.key_id or not token.delivery_snapshot:
        raise HTTPException(status_code=404, detail="Material not found.")

    settings = get_settings()

    if token.key_id != settings.email_derivation_key_id:
        raise HTTPException(status_code=404, detail="Material not found.")

    if not settings.email_derivation_key:
        raise HTTPException(status_code=503, detail="Material unavailable.")

    user = db.get(User, token.user_id)

    if user is None:
        raise HTTPException(status_code=404, detail="Material not found.")

    snapshot = token.delivery_snapshot

    if snapshot.get("recipient_email") != data.recipient_email:
        raise HTTPException(status_code=404, detail="Material not found.")

    raw_token = derive_verification_token(
        token_id=token.id,
        user_id=token.user_id,
        snapshot=snapshot,
        key=settings.email_derivation_key.get_secret_value(),
    )

    action_url = (
        f"{settings.frontend_origin.rstrip('/')}/verify-email"
        f"?token={quote(raw_token, safe='')}"
    )

    return {
        "template_key": data.template_key,
        "operation_id": str(token.id),
        "user_id": str(user.id),
        "recipient_email": user.email,
        "full_name": snapshot["full_name"],
        "action_url": action_url,
    }
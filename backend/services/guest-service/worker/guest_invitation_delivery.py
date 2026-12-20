import time

import httpx
from sqlalchemy import select

from app.core.settings import get_settings
from app.database.session import get_session_factory
from app.models import IdempotencyRecord
from app.modules.guest_invitations.service import INVITATION_OPERATIONS
from app.modules.public_rsvp.service import RSVP_OPERATION


def enqueue_notification(operation: IdempotencyRecord) -> None:
    settings = get_settings()
    if not settings.invitation_delivery_enabled or settings.notification_service_token is None or not settings.notification_service_url:
        return
    payload = operation.response_payload
    is_rsvp_confirmation = operation.operation == RSVP_OPERATION
    key = f"guest:rsvp-confirmation:v1:{operation.id}" if is_rsvp_confirmation else f"guest:invitation:v1:{operation.id}"
    response = httpx.post(
        f"{settings.notification_service_url.rstrip('/')}/internal/notifications/email-jobs",
        json={
            "template_key": "RSVP_CONFIRMATION" if is_rsvp_confirmation else "GUEST_INVITATION",
            "recipient_email": payload["recipient_email"],
            "idempotency_key": key,
            "template_data": {
                "operation_id": str(operation.id),
                "invitation_id": payload["invitation_id"],
                "wedding_id": payload["wedding_id"],
                "household_id": payload["household_id"],
            },
        },
        headers={"Authorization": f"Bearer {settings.notification_service_token.get_secret_value()}", "Idempotency-Key": key, "Accept": "application/json"},
        timeout=settings.notification_service_timeout_seconds,
        follow_redirects=False,
        trust_env=False,
    )
    if response.status_code not in {200, 201}:
        raise RuntimeError(f"NOTIFICATION_{response.status_code}")


def process_pending_guest_invitation_deliveries() -> int:
    settings = get_settings()
    with get_session_factory()() as db:
        operations = db.scalars(select(IdempotencyRecord).where(
            IdempotencyRecord.operation.in_((*INVITATION_OPERATIONS, RSVP_OPERATION)),
            IdempotencyRecord.notification_state == "PENDING",
        ).order_by(IdempotencyRecord.created_at).limit(settings.invitation_delivery_batch_size).with_for_update(skip_locked=True)).all()
        delivered = 0
        for operation in operations:
            try:
                enqueue_notification(operation)
                operation.notification_state = "ENQUEUED"
                operation.last_delivery_error_code = None
                delivered += 1
            except Exception as error:
                operation.delivery_attempts += 1
                operation.last_delivery_error_code = str(error)[:100]
        db.commit()
        return delivered


def run() -> None:
    settings = get_settings()
    while True:
        process_pending_guest_invitation_deliveries()
        time.sleep(settings.invitation_delivery_poll_seconds)


if __name__ == "__main__":
    run()

import time

from sqlalchemy import select

from app.core.settings import get_settings
from app.database import get_session_factory
from app.models import IdempotencyRecord
from app.modules.invitations.delivery import (
    NotificationClient,
    NotificationDeliveryError,
)


def pending_invitation_operations(
    db,
    batch_size: int,
) -> list[IdempotencyRecord]:
    return list(
        db.scalars(
            select(IdempotencyRecord)
            .where(
                IdempotencyRecord.operation.in_(
                    {
                        "ORGANISER_INVITATION_CREATE",
                        "ORGANISER_INVITATION_RESEND",
                    }
                ),
                IdempotencyRecord.notification_state == "PENDING",
            )
            .order_by(IdempotencyRecord.created_at.asc())
            .limit(batch_size)
            .with_for_update(skip_locked=True)
        ).all()
    )


def deliver_operation(operation: IdempotencyRecord) -> None:
    snapshot = operation.response_payload["delivery"]

    NotificationClient().create_organiser_invitation_email_job(
        operation_id=str(operation.id),
        invitation_id=snapshot["invitation_id"],
        wedding_id=snapshot["wedding_id"],
        recipient_email=snapshot["recipient_email"],
    )


def process_pending_invitation_deliveries() -> int:
    settings = get_settings()
    session_factory = get_session_factory()

    processed_count = 0

    with session_factory() as db:
        operations = pending_invitation_operations(
            db,
            settings.invitation_delivery_batch_size,
        )

        for operation in operations:
            try:
                deliver_operation(operation)

                operation.notification_state = "ENQUEUED"
                operation.last_delivery_error_code = None

                processed_count += 1

            except NotificationDeliveryError as error:
                operation.delivery_attempts = (
                    operation.delivery_attempts or 0
                ) + 1

                operation.last_delivery_error_code = str(error)

        db.commit()

    return processed_count


def run() -> None:
    settings = get_settings()

    while True:
        process_pending_invitation_deliveries()
        time.sleep(settings.invitation_delivery_poll_seconds)


if __name__ == "__main__":
    run()
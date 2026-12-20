from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import NotificationAttempt, NotificationJob
from app.modules.delivery.provider import (
    DeliveryOutcome,
    EmailMessage,
    SesProvider,
)
from app.modules.email.identity_material import (
    IdentityMaterialClient,
    MaterialError,
)
from app.modules.email.identity_rendering import (
    render_verification_email,
)
from app.modules.email.organiser_invitation_rendering import (
    render_organiser_invitation_email,
)
from app.modules.email.wedding_material import (
    WeddingMaterialClient,
    WeddingMaterialError,
)
from app.modules.email.guest_material import GuestMaterialClient, GuestMaterialError
from app.modules.email.guest_invitation_rendering import render_guest_invitation_email
from app.modules.email.rsvp_confirmation_rendering import render_rsvp_confirmation_email


def recover_expired_leases(db: Session) -> None:
    now = datetime.now(timezone.utc)

    jobs = db.scalars(
        select(NotificationJob)
        .where(
            NotificationJob.status == "PROCESSING",
            NotificationJob.lease_expires_at <= now,
        )
        .with_for_update(skip_locked=True)
    ).all()

    for job in jobs:
        job.locked_at = None
        job.locked_by = None
        job.lease_expires_at = None

        if job.attempt_count >= job.max_attempts:
            job.status = "FAILED"
        else:
            job.status = "PENDING"
            job.next_attempt_at = now

    db.commit()


def claim_due_job_ids(
    db: Session,
    worker_id: str,
    batch_size: int,
) -> list:
    now = datetime.now(timezone.utc)

    jobs = db.scalars(
        select(NotificationJob)
        .where(
            NotificationJob.status == "PENDING",
            NotificationJob.next_attempt_at <= now,
        )
        .order_by(NotificationJob.next_attempt_at)
        .limit(batch_size)
        .with_for_update(skip_locked=True)
    ).all()

    job_ids = []

    for job in jobs:
        job.status = "PROCESSING"
        job.locked_at = now
        job.locked_by = worker_id
        job.lease_expires_at = now + timedelta(minutes=5)
        job_ids.append(job.id)

    db.commit()

    return job_ids


def fail_or_retry(
    db: Session,
    job: NotificationJob,
    attempt: NotificationAttempt,
    error_code: str,
    retryable: bool,
) -> None:
    now = datetime.now(timezone.utc)

    attempt.status = "FAILED"
    attempt.error_code = error_code
    attempt.finished_at = now

    job.last_error_code = error_code
    job.locked_at = None
    job.locked_by = None
    job.lease_expires_at = None

    if retryable and job.attempt_count < job.max_attempts:
        retry_delay = 60 * (2 ** max(job.attempt_count - 1, 0))
        job.status = "PENDING"
        job.next_attempt_at = now + timedelta(seconds=retry_delay)
    else:
        job.status = "FAILED"

    db.commit()


def render_identity_message(job: NotificationJob) -> EmailMessage:
    material = IdentityMaterialClient().resolve(
        template_key=job.template_key,
        operation_id=str(job.payload["operation_id"]),
        user_id=str(job.payload["user_id"]),
        recipient_email=job.recipient_email,
    )

    return render_verification_email(material)


def invitation_job_key(operation_id: str) -> str:
    return f"wedding:organiser-invitation:v1:{operation_id}"


def render_organiser_invitation_message(
    job: NotificationJob,
) -> EmailMessage:
    operation_id = str(job.payload["operation_id"])
    invitation_id = str(job.payload["invitation_id"])
    wedding_id = str(job.payload["wedding_id"])

    material = WeddingMaterialClient().get_organiser_invitation_material(
        operation_id=operation_id,
        invitation_id=invitation_id,
        wedding_id=wedding_id,
        recipient_email=job.recipient_email,
        job_key=invitation_job_key(operation_id),
    )

    return render_organiser_invitation_email(material)


def render_guest_invitation_message(job: NotificationJob) -> EmailMessage:
    material = GuestMaterialClient().get_material(
        template_key="GUEST_INVITATION",
        operation_id=str(job.payload["operation_id"]),
        invitation_id=str(job.payload["invitation_id"]),
        wedding_id=str(job.payload["wedding_id"]),
        household_id=str(job.payload["household_id"]),
        recipient_email=job.recipient_email,
        job_key=f"guest:invitation:v1:{job.payload['operation_id']}",
    )
    return render_guest_invitation_email(material)


def render_rsvp_confirmation_message(job: NotificationJob) -> EmailMessage:
    material = GuestMaterialClient().get_material(
        template_key="RSVP_CONFIRMATION",
        operation_id=str(job.payload["operation_id"]),
        invitation_id=str(job.payload["invitation_id"]),
        wedding_id=str(job.payload["wedding_id"]),
        household_id=str(job.payload["household_id"]),
        recipient_email=job.recipient_email,
        job_key=f"guest:rsvp-confirmation:v1:{job.payload['operation_id']}",
    )
    return render_rsvp_confirmation_email(material)


def render_message(job: NotificationJob) -> EmailMessage:
    if job.template_key == "EMAIL_VERIFICATION":
        return render_identity_message(job)

    if job.template_key == "ORGANISER_INVITATION":
        return render_organiser_invitation_message(job)

    if job.template_key == "GUEST_INVITATION":
        return render_guest_invitation_message(job)

    if job.template_key == "RSVP_CONFIRMATION":
        return render_rsvp_confirmation_message(job)

    raise ValueError("Unsupported notification template.")


def process_job(
    db: Session,
    job_id,
    provider: SesProvider,
) -> None:
    job = db.get(NotificationJob, job_id)

    if job is None or job.status != "PROCESSING":
        return

    job.attempt_count += 1

    attempt = NotificationAttempt(
        notification_job_id=job.id,
        attempt_number=job.attempt_count,
        provider_name=provider.name,
        status="STARTED",
    )

    db.add(attempt)
    db.commit()

    try:
        message = render_message(job)

    except MaterialError as error:
        fail_or_retry(
            db=db,
            job=job,
            attempt=attempt,
            error_code=error.code,
            retryable=error.retryable,
        )
        return

    except WeddingMaterialError:
        fail_or_retry(
            db=db,
            job=job,
            attempt=attempt,
            error_code="WEDDING_MATERIAL_UNAVAILABLE",
            retryable=True,
        )
        return

    except GuestMaterialError as error:
        fail_or_retry(db=db, job=job, attempt=attempt, error_code="GUEST_MATERIAL_UNAVAILABLE", retryable=error.retryable)
        return

    except (KeyError, TypeError, ValueError):
        fail_or_retry(
            db=db,
            job=job,
            attempt=attempt,
            error_code="TEMPLATE_PAYLOAD_INVALID",
            retryable=False,
        )
        return

    result = provider.send(message)
    now = datetime.now(timezone.utc)

    if result.outcome == DeliveryOutcome.ACCEPTED:
        attempt.status = "SENT"
        attempt.provider_message_id = result.provider_message_id
        attempt.finished_at = now

        job.status = "SENT"
        job.sent_at = now
        job.provider_message_id = result.provider_message_id
        job.locked_at = None
        job.locked_by = None
        job.lease_expires_at = None

        db.commit()
        return

    fail_or_retry(
        db=db,
        job=job,
        attempt=attempt,
        error_code=result.error_code or "PROVIDER_UNAVAILABLE",
        retryable=result.outcome == DeliveryOutcome.RETRYABLE,
    )

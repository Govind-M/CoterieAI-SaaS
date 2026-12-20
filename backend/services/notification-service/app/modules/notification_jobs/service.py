import hashlib
import json

from fastapi import HTTPException, status
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.service_auth import Caller
from app.models import IdempotencyRecord, NotificationJob
from app.modules.notification_jobs.schemas import CreateEmailJobRequest


operation = "EMAIL_JOB_CREATE"


def request_hash(data: CreateEmailJobRequest) -> str:
    value = data.model_dump(mode="json")
    encoded = json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")

    return hashlib.sha256(encoded).hexdigest()


def idempotency_lock_key(value: str) -> int:
    digest = hashlib.sha256(value.encode("utf-8")).digest()
    return int.from_bytes(digest[:8], signed=True)


def enqueue_email_job(
    db: Session,
    caller: Caller,
    data: CreateEmailJobRequest,
) -> tuple[NotificationJob, bool]:
    if not caller.permits(data.template_key):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "TEMPLATE_FORBIDDEN",
                "message": "This service cannot create the requested template.",
            },
        )

    fingerprint = request_hash(data)

    try:
        db.execute(
            text("SELECT pg_advisory_xact_lock(:key)"),
            {"key": idempotency_lock_key(data.idempotency_key)},
        )

        existing_record = db.scalar(
            select(IdempotencyRecord).where(
                IdempotencyRecord.operation == operation,
                IdempotencyRecord.idempotency_key == data.idempotency_key,
            )
        )

        if existing_record is not None:
            if existing_record.request_hash != fingerprint:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail={
                        "code": "IDEMPOTENCY_CONFLICT",
                        "message": "Idempotency key conflicts with an accepted request.",
                    },
                )

            existing_job = db.get(
                NotificationJob,
                existing_record.notification_job_id,
            )

            if existing_job is None:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail={
                        "code": "IDEMPOTENCY_CONFLICT",
                        "message": "Idempotency record is invalid.",
                    },
                )

            return existing_job, False

        job = NotificationJob(
            recipient_email=data.recipient_email,
            template_key=data.template_key,
            payload=data.template_data.model_dump(mode="json"),
            status="PENDING",
            attempt_count=0,
            max_attempts=3,
        )

        db.add(job)
        db.flush()

        record = IdempotencyRecord(
            operation=operation,
            idempotency_key=data.idempotency_key,
            request_hash=fingerprint,
            notification_job_id=job.id,
        )

        db.add(record)
        db.commit()
        db.refresh(job)

        return job, True

    except HTTPException:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "code": "NOTIFICATION_DATABASE_UNAVAILABLE",
                "message": "Notification job could not be created.",
            },
        )
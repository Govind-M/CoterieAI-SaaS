import hmac

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.core.service_auth import Caller
from app.database import get_db
from app.modules.notification_jobs.schemas import (
    CreateEmailJobRequest,
    EmailJobResponse,
)
from app.modules.notification_jobs.service import enqueue_email_job


router = APIRouter(
    prefix="/internal/notifications/email-jobs",
    tags=["Internal Notification Jobs"],
)


@router.post("", response_model=EmailJobResponse)
def create_email_job(
    request: Request,
    data: CreateEmailJobRequest,
    idempotency_key: str | None = Header(
        default=None,
        alias="Idempotency-Key",
    ),
    db: Session = Depends(get_db),
) -> JSONResponse:
    if (
        idempotency_key is None
        or not hmac.compare_digest(idempotency_key, data.idempotency_key)
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={
                "code": "IDEMPOTENCY_KEY_INVALID",
                "message": "Matching Idempotency-Key is required.",
            },
        )

    caller: Caller = request.state.caller
    job, created = enqueue_email_job(db, caller, data)

    response = EmailJobResponse(
        job_id=job.id,
        status=job.status,
    )

    return JSONResponse(
        status_code=(
            status.HTTP_201_CREATED
            if created
            else status.HTTP_200_OK
        ),
        content=response.model_dump(mode="json"),
    )
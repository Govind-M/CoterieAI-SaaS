import signal
import uuid
from threading import Event

from app.core.settings import get_settings
from app.database import get_engine, get_session_factory
from app.modules.delivery.provider import SesProvider
from app.modules.notification_jobs.worker_service import (
    claim_due_job_ids,
    process_job,
    recover_expired_leases,
)


def main() -> None:
    settings = get_settings()
    provider = SesProvider(settings)

    if not provider.ready:
        raise RuntimeError("SES provider is not configured.")

    worker_id = f"notification-worker:{uuid.uuid4()}"
    session_factory = get_session_factory()
    stop_event = Event()

    def stop_handler(*_):
        stop_event.set()

    signal.signal(signal.SIGINT, stop_handler)
    signal.signal(signal.SIGTERM, stop_handler)

    try:
        while not stop_event.is_set():
            with session_factory() as db:
                recover_expired_leases(db)

                job_ids = claim_due_job_ids(
                    db=db,
                    worker_id=worker_id,
                    batch_size=settings.worker_batch_size,
                )

            for job_id in job_ids:
                with session_factory() as db:
                    process_job(
                        db=db,
                        job_id=job_id,
                        provider=provider,
                    )

            stop_event.wait(settings.worker_poll_seconds)
    finally:
        get_engine().dispose()


if __name__ == "__main__":
    main()
from fastapi import FastAPI
from sqlalchemy import text

from app.core.service_auth import InternalServiceAuth
from app.database import get_engine
from app.modules.notification_jobs.routes import router as notification_jobs_router


app = FastAPI(title="CorterieAI Notification Service")

app.add_middleware(InternalServiceAuth)

app.include_router(notification_jobs_router)


@app.get("/")
def root() -> dict[str, str]:
    return {"service": "notification-service"}


@app.get("/health")
def health_check() -> dict[str, str]:
    try:
        with get_engine().connect() as connection:
            connection.execute(text("SELECT 1"))
    except Exception:
        return {"status": "unhealthy"}

    return {"status": "ok"}
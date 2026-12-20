from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.routes.auth import router as auth_router
from app.integrations.notification_material import router as notification_material_router

settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description="Authentication and account management for CorterieAI.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=[
        "Authorization",
        "Content-Type",
        settings.csrf_header_name,
    ],
)


app.include_router(auth_router)
app.include_router(notification_material_router)

@app.get("/health", tags=["system"])
def health_check() -> dict[str, str]:

    return {
        "status": "healthy",
        "service": "identity-service",
        "environment": settings.environment,
    }



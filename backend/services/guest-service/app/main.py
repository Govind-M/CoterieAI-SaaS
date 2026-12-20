from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.errors import ApiError, api_error_handler, error_body
from app.core.settings import get_settings
from app.modules.guests.routes import router as guest_router
from app.modules.guest_invitations.routes import router as guest_invitation_router
from app.modules.guest_invitations.material import router as guest_invitation_material_router
from app.modules.public_rsvp.routes import router as public_rsvp_router


settings = get_settings()

app = FastAPI(title=settings.app_name, version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization", "Accept", "Idempotency-Key"],
)

app.add_exception_handler(ApiError, api_error_handler)
app.include_router(guest_router)
app.include_router(guest_invitation_router)
app.include_router(guest_invitation_material_router)
app.include_router(public_rsvp_router)


@app.exception_handler(RequestValidationError)
async def validation_error_handler(_: Request, __: RequestValidationError) -> JSONResponse:
    return JSONResponse(
        status_code=422,
        content=error_body("VALIDATION_ERROR", "Request validation failed."),
    )


@app.exception_handler(Exception)
async def internal_error_handler(_: Request, __: Exception) -> JSONResponse:
    return JSONResponse(
        status_code=500,
        content=error_body("INTERNAL_ERROR", "The request could not be completed."),
    )


@app.get("/")
def root() -> dict:
    return {
        "service": settings.app_name,
        "status": "running",
        "version": "0.1.0",
    }


@app.get("/health")
def health() -> dict:
    return {
        "service": settings.app_name,
        "status": "healthy",
    }

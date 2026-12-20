import hmac
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.dependencies import CurrentUser
from app.models import RefreshSession
from app.schemas import (
    AuthResponse,
    LoginRequest,
    MessageResponse,
    RegisterRequest,
    ResendVerificationRequest,
    UserResponse,
    VerifyEmailRequest,
)
from app.security import create_access_token, hash_token
from app.services.auth_service import register_user, resend_verification
from app.services.session_service import (
    AuthenticationError,
    authenticate,
    revoke_all_active_sessions,
    rotate_refresh_session,
)
from app.services.token_service import verify_email_token


router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])


def session_error(error: AuthenticationError) -> HTTPException:
    return HTTPException(
        status_code=error.status_code,
        detail={
            "code": error.code,
            "message": error.message,
        },
    )


def set_session_cookies(
    response: JSONResponse,
    refresh_token: str,
    csrf_token: str,
) -> None:
    settings = get_settings()
    max_age = settings.refresh_token_days * 24 * 60 * 60

    response.set_cookie(
        key=settings.refresh_cookie_name,
        value=refresh_token,
        max_age=max_age,
        httponly=True,
        secure=settings.is_production(),
        samesite="lax",
        path="/api/v1/auth",
    )
    response.set_cookie(
        key=settings.csrf_cookie_name,
        value=csrf_token,
        max_age=max_age,
        httponly=False,
        secure=settings.is_production(),
        samesite="lax",
        path="/",
    )


def clear_session_cookies(response: JSONResponse) -> None:
    settings = get_settings()

    response.delete_cookie(
        key=settings.refresh_cookie_name,
        path="/api/v1/auth",
        secure=settings.is_production(),
        samesite="lax",
    )
    response.delete_cookie(
        key=settings.csrf_cookie_name,
        path="/",
        secure=settings.is_production(),
        samesite="lax",
    )


def validate_csrf(request: Request) -> None:
    settings = get_settings()
    csrf_cookie = request.cookies.get(settings.csrf_cookie_name)
    csrf_header = request.headers.get(settings.csrf_header_name)

    if (
        not csrf_cookie
        or not csrf_header
        or not hmac.compare_digest(csrf_cookie, csrf_header)
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "INVALID_CSRF_TOKEN",
                "message": "CSRF validation failed.",
            },
        )


def build_auth_response(
    user,
    refresh_token: str,
    csrf_token: str,
) -> JSONResponse:
    access_token, _ = create_access_token(user.id)
    body = AuthResponse(
        access_token=access_token,
        user=UserResponse.model_validate(user),
    )

    response = JSONResponse(
        status_code=status.HTTP_200_OK,
        content=body.model_dump(mode="json"),
    )
    set_session_cookies(response, refresh_token, csrf_token)
    return response


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
)
def register(
    data: RegisterRequest,
    db: Session = Depends(get_db),
) -> UserResponse:
    try:
        user, _ = register_user(db, data)
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "REGISTRATION_FAILED",
                "message": str(error),
            },
        )

    return UserResponse.model_validate(user)


@router.post("/verify-email", response_model=MessageResponse)
def verify_email(
    data: VerifyEmailRequest,
    db: Session = Depends(get_db),
) -> MessageResponse:
    try:
        verify_email_token(db, data.token)
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "code": "EMAIL_VERIFICATION_FAILED",
                "message": str(error),
            },
        )

    return MessageResponse(message="Email verified successfully.")


@router.post("/resend-verification", response_model=MessageResponse)
def resend_email_verification(
    data: ResendVerificationRequest,
    db: Session = Depends(get_db),
) -> MessageResponse:
    resend_verification(db, str(data.email))

    return MessageResponse(
        message="If an eligible account exists, a verification email will be sent."
    )


@router.post("/login", response_model=AuthResponse)
def login(
    data: LoginRequest,
    db: Session = Depends(get_db),
) -> JSONResponse:
    try:
        user, _, refresh_token, csrf_token = authenticate(db, data)
    except AuthenticationError as error:
        raise session_error(error)

    return build_auth_response(user, refresh_token, csrf_token)


@router.post("/refresh", response_model=AuthResponse)
def refresh(
    request: Request,
    db: Session = Depends(get_db),
) -> JSONResponse:
    validate_csrf(request)

    settings = get_settings()
    refresh_token = request.cookies.get(settings.refresh_cookie_name)

    if not refresh_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "code": "INVALID_REFRESH_TOKEN",
                "message": "Refresh token is missing.",
            },
        )

    try:
        user, _, new_refresh_token, csrf_token = rotate_refresh_session(
            db,
            refresh_token,
        )
    except AuthenticationError as error:
        raise session_error(error)

    return build_auth_response(user, new_refresh_token, csrf_token)


@router.post("/logout", response_model=MessageResponse)
def logout(
    request: Request,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
) -> JSONResponse:
    validate_csrf(request)

    settings = get_settings()
    refresh_token = request.cookies.get(settings.refresh_cookie_name)

    if refresh_token:
        session = db.scalar(
            select(RefreshSession).where(
                RefreshSession.token_hash == hash_token(refresh_token)
            )
        )

        if (
            session is not None
            and session.user_id == current_user.id
            and session.used_at is None
            and session.revoked_at is None
        ):
            session.revoked_at = datetime.now(timezone.utc)
            db.commit()

    body = MessageResponse(message="Logged out successfully.")
    response = JSONResponse(
        status_code=status.HTTP_200_OK,
        content=body.model_dump(mode="json"),
    )
    clear_session_cookies(response)
    return response


@router.post("/logout-all", response_model=MessageResponse)
def logout_all(
    request: Request,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
) -> JSONResponse:
    validate_csrf(request)

    revoke_all_active_sessions(db, current_user.id)
    db.commit()

    body = MessageResponse(message="Logged out from all devices successfully.")
    response = JSONResponse(
        status_code=status.HTTP_200_OK,
        content=body.model_dump(mode="json"),
    )
    clear_session_cookies(response)
    return response


@router.get("/me")
def current_authenticated_user(
    current_user: CurrentUser,
) -> dict:
    return {
        "success": True,
        "message": "Current user retrieved successfully.",
        "data": {
            "user": UserResponse.model_validate(current_user).model_dump(
                mode="json"
            ),
        },
    }
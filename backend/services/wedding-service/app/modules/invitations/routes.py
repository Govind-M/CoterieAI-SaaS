from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.core.settings import get_settings
from app.database import get_db
from app.dependencies import CurrentUser, IdempotencyKey
from app.modules.invitations import service
from app.modules.invitations.schemas import CreateInvitationRequest


router = APIRouter(
    prefix="/api/v1",
    tags=["Organiser invitations"],
)


def ensure_invitations_enabled() -> None:
    if not get_settings().organiser_invitations_enabled:
        raise ApiError(
            503,
            "INVITATIONS_DISABLED",
            "Organiser invitations are not enabled.",
        )


def success(
    data: object,
    message: str,
    meta: dict | None = None,
) -> dict:
    response = {
        "success": True,
        "message": message,
        "data": data,
    }

    if meta is not None:
        response["meta"] = meta

    return response


@router.get(
    "/weddings/{wedding_id}/invitations",
    dependencies=[Depends(ensure_invitations_enabled)],
)
def list_wedding_invitations(
    wedding_id: UUID,
    current_user: CurrentUser,
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> dict:
    invitations, meta = service.list_invitations(
        db,
        current_user.user_id,
        wedding_id,
        page,
        limit,
    )

    return success(
        invitations,
        "Wedding invitations retrieved successfully.",
        meta,
    )


@router.post(
    "/weddings/{wedding_id}/invitations",
    status_code=201,
    dependencies=[Depends(ensure_invitations_enabled)],
)
def create_wedding_invitation(
    wedding_id: UUID,
    data: CreateInvitationRequest,
    current_user: CurrentUser,
    idempotency_key: IdempotencyKey,
    db: Session = Depends(get_db),
) -> dict:
    invitation = service.create_invitation(
        db,
        current_user.user_id,
        wedding_id,
        data,
        idempotency_key,
    )

    return success(
        invitation,
        "Invitation created successfully.",
    )


@router.post(
    "/weddings/{wedding_id}/invitations/{invitation_id}/resend",
    dependencies=[Depends(ensure_invitations_enabled)],
)
def resend_wedding_invitation(
    wedding_id: UUID,
    invitation_id: UUID,
    current_user: CurrentUser,
    idempotency_key: IdempotencyKey,
    db: Session = Depends(get_db),
) -> dict:
    invitation = service.resend_invitation(
        db,
        current_user.user_id,
        wedding_id,
        invitation_id,
        idempotency_key,
    )

    return success(
        invitation,
        "Invitation resent successfully.",
    )


@router.delete(
    "/weddings/{wedding_id}/invitations/{invitation_id}",
    dependencies=[Depends(ensure_invitations_enabled)],
)
def revoke_wedding_invitation(
    wedding_id: UUID,
    invitation_id: UUID,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
) -> dict:
    invitation = service.revoke_invitation(
        db,
        current_user.user_id,
        wedding_id,
        invitation_id,
    )

    return success(
        invitation,
        "Invitation revoked successfully.",
    )


@router.post(
    "/organiser-invitations/{token}/accept",
    dependencies=[Depends(ensure_invitations_enabled)],
)
def accept_wedding_invitation(
    token: str,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
) -> dict:
    result = service.decide_invitation(
        db,
        current_user.user_id,
        current_user.email,
        token,
        accept=True,
    )

    return success(
        result,
        "Invitation accepted successfully.",
    )


@router.post(
    "/organiser-invitations/{token}/decline",
    dependencies=[Depends(ensure_invitations_enabled)],
)
def decline_wedding_invitation(
    token: str,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
) -> dict:
    result = service.decide_invitation(
        db,
        current_user.user_id,
        current_user.email,
        token,
        accept=False,
    )

    return success(
        result,
        "Invitation declined successfully.",
    )


@router.get(
    "/me/organiser-invitations",
    dependencies=[Depends(ensure_invitations_enabled)],
)
def my_pending_organiser_invitations(
    current_user: CurrentUser,
    db: Session = Depends(get_db),
) -> dict:
    invitations = service.list_my_pending_invitations(
        db,
        current_user.email,
    )

    return success(
        invitations,
        "Pending organiser invitations retrieved successfully.",
    )


@router.post(
    "/me/organiser-invitations/{invitation_id}/accept",
    dependencies=[Depends(ensure_invitations_enabled)],
)
def accept_my_organiser_invitation(
    invitation_id: UUID,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
) -> dict:
    result = service.decide_my_invitation(
        db,
        current_user.user_id,
        current_user.email,
        invitation_id,
        accept=True,
    )

    return success(result, "Invitation accepted successfully.")


@router.post(
    "/me/organiser-invitations/{invitation_id}/decline",
    dependencies=[Depends(ensure_invitations_enabled)],
)
def decline_my_organiser_invitation(
    invitation_id: UUID,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
) -> dict:
    result = service.decide_my_invitation(
        db,
        current_user.user_id,
        current_user.email,
        invitation_id,
        accept=False,
    )

    return success(result, "Invitation declined successfully.")

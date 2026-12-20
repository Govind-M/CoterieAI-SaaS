import hashlib
import json
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.core.settings import get_settings
from app.models import (
    IdempotencyRecord,
    OrganiserInvitation,
    Wedding,
    WeddingMembership,
)
from app.modules.invitations import repository
from app.modules.invitations.schemas import (
    CreateInvitationRequest,
    InvitationDecisionResponse,
    InvitationResponse,
)
from app.modules.invitations.tokens import (
    derive_invitation_token,
    invitation_acceptance_url,
    invitation_token_hash,
    validate_invitation_token_shape,
)


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def invitation_view(
    invitation: OrganiserInvitation,
    now: datetime,
) -> dict:
    status = invitation.status

    if (
        invitation.status == "PENDING"
        and invitation.expires_at <= now
    ):
        status = "EXPIRED"

    return InvitationResponse(
        id=invitation.id,
        wedding_id=invitation.wedding_id,
        email=invitation.email,
        intended_role=invitation.intended_role,
        status=status,
        expires_at=invitation.expires_at,
        accepted_at=invitation.accepted_at,
        created_at=invitation.created_at,
    ).model_dump(mode="json")


def pending_invitation_view(
    invitation: OrganiserInvitation,
    wedding: Wedding,
    now: datetime,
) -> dict:
    return {
        **invitation_view(invitation, now),
        "wedding": {
            "title": (
                f"{wedding.bride_name} & {wedding.groom_name}'s Wedding"
            ),
            "bride_name": wedding.bride_name,
            "groom_name": wedding.groom_name,
            "wedding_date": (
                wedding.wedding_date.isoformat()
                if wedding.wedding_date is not None
                else None
            ),
            "location": (
                wedding.primary_location.get("name")
                if isinstance(wedding.primary_location, dict)
                else None
            ),
        },
    }


def request_fingerprint(payload: dict) -> str:
    serialized = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
    )

    return hashlib.sha256(
        serialized.encode("utf-8")
    ).hexdigest()


def require_admin(
    db: Session,
    user_id: UUID,
    wedding_id: UUID,
) -> None:
    membership = repository.get_active_membership(
        db,
        user_id,
        wedding_id,
    )

    if membership is None:
        raise ApiError(
            404,
            "WORKSPACE_NOT_FOUND",
            "Wedding workspace not found.",
        )

    if membership.role != "ADMIN":
        raise ApiError(
            403,
            "ADMIN_REQUIRED",
            "Administrator access is required.",
        )


def require_active_wedding(
    db: Session,
    wedding_id: UUID,
):
    wedding = repository.get_active_wedding_for_update(
        db,
        wedding_id,
    )

    if wedding is None:
        raise ApiError(
            404,
            "WORKSPACE_NOT_FOUND",
            "Wedding workspace not found.",
        )

    return wedding


def admin_slots_reserved(
    db: Session,
    wedding_id: UUID,
    now: datetime,
) -> int:
    return (
        repository.count_active_admins(db, wedding_id)
        + repository.count_pending_admin_invitations(
            db,
            wedding_id,
            now,
        )
    )


def create_delivery_snapshot(
    operation_id: UUID,
    invitation: OrganiserInvitation,
) -> dict:
    return {
        "version": 1,
        "operation_id": str(operation_id),
        "invitation_id": str(invitation.id),
        "wedding_id": str(invitation.wedding_id),
        "recipient_email": invitation.email,
        "intended_role": invitation.intended_role,
        "expires_at": invitation.expires_at.isoformat(),
        "key_id": get_settings().invitation_key_id,
    }


def get_replay_response(
    db: Session,
    user_id: UUID,
    operation: str,
    idempotency_key: str,
    fingerprint: str,
    now: datetime,
) -> dict | None:
    record = repository.get_idempotency_record(
        db,
        user_id,
        operation,
        idempotency_key,
    )

    if record is None:
        return None

    if record.expires_at <= now:
        repository.delete_idempotency_record(db, record)
        db.flush()
        return None

    if record.request_fingerprint != fingerprint:
        raise ApiError(
            409,
            "IDEMPOTENCY_CONFLICT",
            "This Idempotency-Key was already used with different request data.",
        )

    return record.response_payload["response"]


def create_invitation(
    db: Session,
    user_id: UUID,
    wedding_id: UUID,
    data: CreateInvitationRequest,
    idempotency_key: str,
) -> dict:
    now = now_utc()

    payload = {
        "wedding_id": str(wedding_id),
        "email": data.email,
        "intended_role": data.intended_role,
    }

    fingerprint = request_fingerprint(payload)

    try:
        require_active_wedding(db, wedding_id)
        require_admin(db, user_id, wedding_id)

        replay = get_replay_response(
            db,
            user_id,
            "ORGANISER_INVITATION_CREATE",
            idempotency_key,
            fingerprint,
            now,
        )

        if replay is not None:
            return replay

        if repository.has_live_duplicate_invitation(
            db,
            wedding_id,
            data.email,
            now,
        ):
            raise ApiError(
                409,
                "INVITATION_DUPLICATE",
                "A live invitation already exists for this email address.",
            )

        if (
            data.intended_role == "ADMIN"
            and admin_slots_reserved(
                db,
                wedding_id,
                now,
            ) >= 4
        ):
            raise ApiError(
                409,
                "ADMIN_CAPACITY",
                "All four Admin places are already used or reserved.",
            )

        invitation = OrganiserInvitation(
            id=uuid4(),
            wedding_id=wedding_id,
            invited_by_user_id=user_id,
            email=data.email,
            intended_role=data.intended_role,
            invitation_token_hash="",
            status="PENDING",
            expires_at=now + timedelta(days=7),
            accepted_at=None,
        )

        operation_id = uuid4()

        raw_token = derive_invitation_token(
            operation_id=operation_id,
            invitation_id=invitation.id,
            wedding_id=wedding_id,
            recipient_email=invitation.email,
            expires_at=invitation.expires_at,
            key_id=get_settings().invitation_key_id,
        )

        invitation_acceptance_url(raw_token)

        invitation.invitation_token_hash = invitation_token_hash(
            raw_token
        )

        repository.add_invitation(db, invitation)
        db.flush()
        db.refresh(invitation)

        response = invitation_view(invitation, now)

        record = IdempotencyRecord(
            id=operation_id,
            wedding_id=wedding_id,
            subject_type="USER",
            subject_id=user_id,
            operation="ORGANISER_INVITATION_CREATE",
            idempotency_key=idempotency_key,
            request_fingerprint=fingerprint,
            response_status=201,
            response_payload={
                "response": response,
                "delivery": create_delivery_snapshot(
                    operation_id,
                    invitation,
                ),
            },
            notification_state="PENDING",
            delivery_attempts=0,
            expires_at=invitation.expires_at + timedelta(hours=24),
        )

        repository.add_idempotency_record(db, record)

        db.commit()
        return response

    except IntegrityError:
        db.rollback()

        raise ApiError(
            409,
            "INVITATION_CONFLICT",
            "The invitation could not be created. Please try again.",
        ) from None


def list_invitations(
    db: Session,
    user_id: UUID,
    wedding_id: UUID,
    page: int,
    limit: int,
) -> tuple[list[dict], dict]:
    now = now_utc()

    require_active_wedding(db, wedding_id)
    require_admin(db, user_id, wedding_id)

    invitations, total = repository.list_invitations(
        db,
        wedding_id,
        page,
        limit,
    )


    total_pages = (
        (total + limit - 1) // limit
        if total
        else 0
    )

    return (
        [
            invitation_view(invitation, now)
            for invitation in invitations
        ],
        {
            "page": page,
            "limit": limit,
            "total_items": total,
            "total_pages": total_pages,
        },
    )


def list_my_pending_invitations(
    db: Session,
    email: str,
) -> list[dict]:
    now = now_utc()
    normalized_email = email.strip().lower()

    return [
        pending_invitation_view(invitation, wedding, now)
        for invitation, wedding in repository.list_pending_invitations_for_email(
            db,
            normalized_email,
            now,
        )
    ]


def resend_invitation(
    db: Session,
    user_id: UUID,
    wedding_id: UUID,
    invitation_id: UUID,
    idempotency_key: str,
) -> dict:
    now = now_utc()

    payload = {
        "wedding_id": str(wedding_id),
        "invitation_id": str(invitation_id),
    }

    fingerprint = request_fingerprint(payload)

    try:
        require_active_wedding(db, wedding_id)
        require_admin(db, user_id, wedding_id)

        replay = get_replay_response(
            db,
            user_id,
            "ORGANISER_INVITATION_RESEND",
            idempotency_key,
            fingerprint,
            now,
        )

        if replay is not None:
            return replay

        invitation = repository.get_invitation_for_update(
            db,
            wedding_id,
            invitation_id,
        )

        if invitation is None:
            raise ApiError(
                404,
                "INVITATION_NOT_FOUND",
                "Invitation was not found.",
            )

        invitation_is_expired = (
            invitation.status == "PENDING"
            and invitation.expires_at <= now
        )

        if (
            invitation.status != "PENDING"
            and not invitation_is_expired
        ):
            raise ApiError(
                409,
                "INVITATION_INELIGIBLE",
                "This invitation cannot be resent.",
            )

        if repository.has_live_duplicate_invitation(
            db,
            wedding_id,
            invitation.email,
            now,
            invitation.id,
        ):
            raise ApiError(
                409,
                "INVITATION_DUPLICATE",
                "A live invitation already exists for this email address.",
            )

        has_existing_admin_reservation = (
            invitation.intended_role == "ADMIN"
            and invitation.status == "PENDING"
            and invitation.expires_at > now
        )

        if (
            invitation.intended_role == "ADMIN"
            and not has_existing_admin_reservation
            and admin_slots_reserved(
                db,
                wedding_id,
                now,
            ) >= 4
        ):
            raise ApiError(
                409,
                "ADMIN_CAPACITY",
                "All four Admin places are already used or reserved.",
            )

        operation_id = uuid4()

        invitation.status = "PENDING"
        invitation.accepted_at = None
        invitation.expires_at = now + timedelta(days=7)

        raw_token = derive_invitation_token(
            operation_id=operation_id,
            invitation_id=invitation.id,
            wedding_id=wedding_id,
            recipient_email=invitation.email,
            expires_at=invitation.expires_at,
            key_id=get_settings().invitation_key_id,
        )

        invitation_acceptance_url(raw_token)

        invitation.invitation_token_hash = invitation_token_hash(
            raw_token
        )

        db.flush()
        db.refresh(invitation)

        response = invitation_view(invitation, now)

        record = IdempotencyRecord(
            id=operation_id,
            wedding_id=wedding_id,
            subject_type="USER",
            subject_id=user_id,
            operation="ORGANISER_INVITATION_RESEND",
            idempotency_key=idempotency_key,
            request_fingerprint=fingerprint,
            response_status=200,
            response_payload={
                "response": response,
                "delivery": create_delivery_snapshot(
                    operation_id,
                    invitation,
                ),
            },
            notification_state="PENDING",
            delivery_attempts=0,
            expires_at=invitation.expires_at + timedelta(hours=24),
        )

        repository.add_idempotency_record(db, record)

        db.commit()
        return response

    except IntegrityError:
        db.rollback()

        raise ApiError(
            409,
            "INVITATION_CONFLICT",
            "The invitation could not be resent. Please try again.",
        ) from None


def revoke_invitation(
    db: Session,
    user_id: UUID,
    wedding_id: UUID,
    invitation_id: UUID,
) -> dict:
    now = now_utc()

    require_active_wedding(db, wedding_id)
    require_admin(db, user_id, wedding_id)

    invitation = repository.get_invitation_for_update(
        db,
        wedding_id,
        invitation_id,
    )

    if invitation is None:
        raise ApiError(
            404,
            "INVITATION_NOT_FOUND",
            "Invitation was not found.",
        )

    invitation_is_expired = (
        invitation.status == "PENDING"
        and invitation.expires_at <= now
    )

    if (
        invitation.status not in {"PENDING", "REVOKED"}
        and not invitation_is_expired
    ):
        raise ApiError(
            409,
            "INVITATION_INELIGIBLE",
            "This invitation cannot be revoked.",
        )

    invitation.status = "REVOKED"

    db.commit()
    db.refresh(invitation)

    return invitation_view(invitation, now)


def decide_invitation(
    db: Session,
    user_id: UUID,
    email: str,
    raw_token: str,
    accept: bool,
) -> dict:
    if not validate_invitation_token_shape(raw_token):
        raise ApiError(
            404,
            "INVITATION_NOT_FOUND",
            "Invitation was not found.",
        )

    now = now_utc()
    token_hash = invitation_token_hash(raw_token)

    try:
        candidate = repository.get_invitation_by_token_hash(
            db,
            token_hash,
        )

        if candidate is None:
            raise ApiError(
                404,
                "INVITATION_NOT_FOUND",
                "Invitation was not found.",
            )

        wedding = require_active_wedding(
            db,
            candidate.wedding_id,
        )

        invitation = repository.get_invitation_by_token_hash_for_update(
            db,
            candidate.id,
            token_hash,
        )

        if invitation is None:
            raise ApiError(
                404,
                "INVITATION_NOT_FOUND",
                "Invitation was not found.",
            )

        if invitation.email != email.strip().lower():
            raise ApiError(
                404,
                "INVITATION_NOT_FOUND",
                "Invitation was not found.",
            )

        if (
            invitation.status != "PENDING"
            or invitation.expires_at <= now
        ):
            raise ApiError(
                409,
                "INVITATION_INELIGIBLE",
                "This invitation is no longer pending or valid.",
            )

        membership_id: UUID | None = None

        if accept:
            if repository.get_any_active_membership(
                db,
                user_id,
            ) is not None:
                raise ApiError(
                    409,
                    "ACTIVE_WEDDING_EXISTS",
                    "You already belong to an active wedding workspace.",
                )

            if (
                invitation.intended_role == "ADMIN"
                and repository.count_active_admins(
                    db,
                    wedding.id,
                ) >= 4
            ):
                raise ApiError(
                    409,
                    "ADMIN_CAPACITY",
                    "No Admin place is available in this workspace.",
                )

            membership = WeddingMembership(
                id=uuid4(),
                wedding_id=wedding.id,
                user_id=user_id,
                role=invitation.intended_role,
                is_active=True,
            )

            repository.add_membership(db, membership)

            invitation.status = "ACCEPTED"
            invitation.accepted_at = now
            membership_id = membership.id
        else:
            invitation.status = "DECLINED"

        db.commit()

        return InvitationDecisionResponse(
            invitation_id=invitation.id,
            wedding_id=wedding.id,
            status=invitation.status,
            membership_id=membership_id,
        ).model_dump(mode="json")

    except IntegrityError:
        db.rollback()

        raise ApiError(
            409,
            "ACTIVE_WEDDING_EXISTS",
            "You already belong to an active wedding workspace.",
        ) from None


def decide_my_invitation(
    db: Session,
    user_id: UUID,
    email: str,
    invitation_id: UUID,
    accept: bool,
) -> dict:
    now = now_utc()

    try:
        invitation = repository.get_invitation_by_id_for_update(
            db,
            invitation_id,
        )

        if invitation is None or invitation.email != email.strip().lower():
            raise ApiError(
                404,
                "INVITATION_NOT_FOUND",
                "Invitation was not found.",
            )

        wedding = require_active_wedding(db, invitation.wedding_id)

        if invitation.status != "PENDING" or invitation.expires_at <= now:
            raise ApiError(
                409,
                "INVITATION_INELIGIBLE",
                "This invitation is no longer pending or valid.",
            )

        membership_id: UUID | None = None

        if accept:
            if repository.get_any_active_membership(db, user_id) is not None:
                raise ApiError(
                    409,
                    "ACTIVE_WEDDING_EXISTS",
                    "You already belong to an active wedding workspace.",
                )

            if (
                invitation.intended_role == "ADMIN"
                and repository.count_active_admins(db, wedding.id) >= 4
            ):
                raise ApiError(
                    409,
                    "ADMIN_CAPACITY",
                    "No Admin place is available in this workspace.",
                )

            membership = WeddingMembership(
                id=uuid4(),
                wedding_id=wedding.id,
                user_id=user_id,
                role=invitation.intended_role,
                is_active=True,
            )
            repository.add_membership(db, membership)
            invitation.status = "ACCEPTED"
            invitation.accepted_at = now
            membership_id = membership.id
        else:
            invitation.status = "DECLINED"

        db.commit()

        return InvitationDecisionResponse(
            invitation_id=invitation.id,
            wedding_id=wedding.id,
            status=invitation.status,
            membership_id=membership_id,
        ).model_dump(mode="json")

    except IntegrityError:
        db.rollback()
        raise ApiError(
            409,
            "ACTIVE_WEDDING_EXISTS",
            "You already belong to an active wedding workspace.",
        ) from None

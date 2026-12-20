import hashlib
import json
import re
import unicodedata
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.models import (
    IdempotencyRecord,
    Wedding,
    WeddingMembership,
    WeddingSettings,
)
from app.modules.weddings import repository
from app.modules.weddings.schemas import (
    ChangeMemberRoleRequest,
    CreateWeddingRequest,
    MembershipResponse,
    PermissionsResponse,
    ReplacePermissionsRequest,
    SettingsResponse,
    UpdateSettingsRequest,
    UpdateWeddingRequest,
    WeddingResponse,
    validate_date_fields,
)


def create_slug(bride_name: str, groom_name: str) -> str:
    value = f"{bride_name}-{groom_name}"
    value = unicodedata.normalize("NFKD", value)
    value = value.encode("ascii", "ignore").decode().lower()
    value = re.sub(r"[^a-z0-9]+", "-", value).strip("-")
    value = value[:80].rstrip("-") or "wedding"

    return f"{value}-{uuid4().hex[:12]}"


def request_fingerprint(data: CreateWeddingRequest) -> str:
    content = json.dumps(
        data.model_dump(mode="json"),
        sort_keys=True,
        separators=(",", ":"),
    )

    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def effective_permissions(
    membership: WeddingMembership,
    stored_permissions: dict[str, str],
) -> dict[str, str]:
    if membership.role == "ADMIN":
        return {
            module_name: "MANAGE"
            for module_name in repository.MODULES
        }

    return {
        module_name: stored_permissions.get(module_name, "NO_ACCESS")
        for module_name in repository.MODULES
    }


def serialize_workspace(
    wedding: Wedding,
    membership: WeddingMembership,
    settings: WeddingSettings,
) -> dict:
    return {
        "wedding": WeddingResponse.model_validate(
            wedding
        ).model_dump(mode="json"),
        "membership": MembershipResponse.model_validate(
            membership
        ).model_dump(mode="json"),
        "settings": SettingsResponse.model_validate(
            settings
        ).model_dump(mode="json"),
    }


def create_workspace(
    db: Session,
    user_id: UUID,
    data: CreateWeddingRequest,
    idempotency_key: str,
) -> dict:
    now = datetime.now(timezone.utc)
    fingerprint = request_fingerprint(data)
    existing_request = repository.get_idempotency_record(
        db,
        user_id,
        idempotency_key,
    )

    if existing_request is not None:
        if existing_request.expires_at > now:
            if existing_request.request_fingerprint != fingerprint:
                raise ApiError(
                    409,
                    "IDEMPOTENCY_CONFLICT",
                    "This Idempotency-Key was already used with different wedding details.",
                )

            return existing_request.response_payload

        db.delete(existing_request)
        db.flush()

    if repository.get_active_membership(db, user_id) is not None:
        raise ApiError(
            409,
            "ACTIVE_WEDDING_EXISTS",
            "You already have an active wedding workspace.",
        )

    try:
        wedding = Wedding(
            id=uuid4(),
            slug=create_slug(data.bride_name, data.groom_name),
            bride_name=data.bride_name,
            groom_name=data.groom_name,
            wedding_date=data.wedding_date,
            date_status=data.date_status,
            approximate_start_date=data.approximate_start_date,
            approximate_end_date=data.approximate_end_date,
            welcome_message=data.welcome_message,
            description=data.description,
            primary_location=data.primary_location.model_dump(),
            status="ACTIVE",
        )

        db.add(wedding)
        db.flush()

        membership = WeddingMembership(
            id=uuid4(),
            wedding_id=wedding.id,
            user_id=user_id,
            role="ADMIN",
            is_active=True,
        )

        settings = WeddingSettings(
            id=uuid4(),
            wedding_id=wedding.id,
            timezone="Asia/Kolkata",
            currency_code="INR",
            date_format="DD_MMM_YYYY",
            time_format="12H",
            rsvp_submissions_open=True,
            default_language="en",
            gallery_visibility="LINK_ONLY",
        )

        db.add_all([membership, settings])
        db.flush()

        payload = serialize_workspace(wedding, membership, settings)

        db.add(
            IdempotencyRecord(
                id=uuid4(),
                wedding_id=wedding.id,
                subject_type="USER",
                subject_id=user_id,
                operation="WEDDING_CREATION",
                idempotency_key=idempotency_key,
                request_fingerprint=fingerprint,
                response_status=201,
                response_payload=payload,
                expires_at=now + timedelta(hours=24),
            )
        )

        db.commit()
    except IntegrityError:
        db.rollback()
        raise ApiError(
            409,
            "WORKSPACE_CONFLICT",
            "A wedding workspace could not be created. Please try again.",
        ) from None

    return payload


def current_workspace(
    db: Session,
    user_id: UUID,
) -> dict | None:
    membership = repository.get_active_membership(db, user_id)

    if membership is None:
        return None

    wedding = repository.get_active_wedding(db, membership.wedding_id)

    if wedding is None:
        return None

    stored_permissions = repository.get_stored_permissions(
        db,
        membership.id,
    )

    return {
        "wedding_id": str(wedding.id),
        "membership_id": str(membership.id),
        "role": membership.role,
        "permissions": effective_permissions(
            membership,
            stored_permissions,
        ),
    }


def wedding_details(
    db: Session,
    user_id: UUID,
    wedding_id: UUID,
) -> dict:
    membership = repository.get_active_membership(db, user_id)

    if membership is None or membership.wedding_id != wedding_id:
        raise ApiError(
            404,
            "WORKSPACE_NOT_FOUND",
            "Wedding workspace not found.",
        )

    wedding = repository.get_active_wedding(db, wedding_id)

    if wedding is None:
        raise ApiError(
            404,
            "WORKSPACE_NOT_FOUND",
            "Wedding workspace not found.",
        )

    return WeddingResponse.model_validate(wedding).model_dump(mode="json")


def wedding_settings(
    db: Session,
    user_id: UUID,
    wedding_id: UUID,
) -> dict:
    membership = repository.get_active_membership(db, user_id)

    if membership is None or membership.wedding_id != wedding_id:
        raise ApiError(
            404,
            "WORKSPACE_NOT_FOUND",
            "Wedding workspace not found.",
        )

    settings = repository.get_settings(db, wedding_id)

    if settings is None:
        raise ApiError(
            503,
            "SETTINGS_UNAVAILABLE",
            "Wedding workspace settings are unavailable.",
        )

    return SettingsResponse.model_validate(settings).model_dump(mode="json")


def require_workspace_access(
    db: Session,
    user_id: UUID,
    wedding_id: UUID,
) -> tuple[Wedding, WeddingMembership]:
    membership = repository.get_active_membership(db, user_id)

    if membership is None or membership.wedding_id != wedding_id:
        raise ApiError(
            404,
            "WORKSPACE_NOT_FOUND",
            "Wedding workspace not found.",
        )

    wedding = repository.get_active_wedding(db, wedding_id)

    if wedding is None:
        raise ApiError(
            404,
            "WORKSPACE_NOT_FOUND",
            "Wedding workspace not found.",
        )

    return wedding, membership


def require_admin(
    db: Session,
    user_id: UUID,
    wedding_id: UUID,
) -> tuple[Wedding, WeddingMembership]:
    wedding, membership = require_workspace_access(
        db,
        user_id,
        wedding_id,
    )

    if membership.role != "ADMIN":
        raise ApiError(
            403,
            "ADMIN_REQUIRED",
            "Administrator access is required.",
        )

    return wedding, membership


def require_wedding_details_permission(
    membership: WeddingMembership,
    stored_permissions: dict[str, str],
    *,
    manage: bool,
) -> None:
    if membership.role == "ADMIN":
        return

    permission = stored_permissions["wedding_details"]

    allowed_permissions = {"MANAGE"} if manage else {"VIEW", "MANAGE"}

    if permission not in allowed_permissions:
        raise ApiError(
            403,
            "INSUFFICIENT_PERMISSION",
            "Wedding details permission is required.",
        )


def update_wedding(
    db: Session,
    user_id: UUID,
    wedding_id: UUID,
    data: UpdateWeddingRequest,
) -> dict:
    wedding, membership = require_workspace_access(
        db,
        user_id,
        wedding_id,
    )

    stored_permissions = repository.get_stored_permissions(
        db,
        membership.id,
    )

    require_wedding_details_permission(
        membership,
        stored_permissions,
        manage=True,
    )

    values = data.model_dump(exclude_unset=True)

    date_status = values.get("date_status", wedding.date_status)
    wedding_date = values.get("wedding_date", wedding.wedding_date)
    approximate_start_date = values.get(
        "approximate_start_date",
        wedding.approximate_start_date,
    )
    approximate_end_date = values.get(
        "approximate_end_date",
        wedding.approximate_end_date,
    )

    try:
        validate_date_fields(
            date_status,
            wedding_date,
            approximate_start_date,
            approximate_end_date,
        )
    except ValidationError:
        raise ApiError(
            422,
            "INVALID_DATE_STATE",
            "Date fields do not match the requested date status.",
        ) from None
    except ValueError as error:
        raise ApiError(
            422,
            "INVALID_DATE_STATE",
            str(error),
        ) from None

    if "primary_location" in values:
        wedding.primary_location = values["primary_location"]

    for field_name, value in values.items():
        setattr(wedding, field_name, value)

    db.commit()
    db.refresh(wedding)

    return WeddingResponse.model_validate(
        wedding
    ).model_dump(mode="json")


def update_wedding_settings(
    db: Session,
    user_id: UUID,
    wedding_id: UUID,
    data: UpdateSettingsRequest,
) -> dict:
    _, membership = require_workspace_access(
        db,
        user_id,
        wedding_id,
    )

    stored_permissions = repository.get_stored_permissions(
        db,
        membership.id,
    )

    require_wedding_details_permission(
        membership,
        stored_permissions,
        manage=True,
    )

    settings = repository.get_settings(db, wedding_id)

    if settings is None:
        raise ApiError(
            503,
            "SETTINGS_UNAVAILABLE",
            "Wedding workspace settings are unavailable.",
        )

    for field_name, value in data.model_dump(
        exclude_unset=True
    ).items():
        setattr(settings, field_name, value)

    db.commit()
    db.refresh(settings)

    return SettingsResponse.model_validate(
        settings
    ).model_dump(mode="json")


def list_members(
    db: Session,
    user_id: UUID,
    wedding_id: UUID,
    page: int,
    limit: int,
) -> tuple[list[dict], dict]:
    require_admin(db, user_id, wedding_id)

    members, total = repository.get_members(
        db,
        wedding_id,
        page,
        limit,
    )

    total_pages = (total + limit - 1) // limit if total else 0

    return (
        [
            MembershipResponse.model_validate(member).model_dump(
                mode="json"
            )
            for member in members
        ],
        {
            "page": page,
            "limit": limit,
            "total_items": total,
            "total_pages": total_pages,
        },
    )


def task_assignees(
    db: Session,
    user_id: UUID,
    wedding_id: UUID,
) -> list[dict]:
    _, membership = require_workspace_access(db, user_id, wedding_id)
    permissions = effective_permissions(
        membership,
        repository.get_stored_permissions(db, membership.id),
    )
    if permissions["tasks"] != "MANAGE":
        raise ApiError(403, "INSUFFICIENT_PERMISSION", "Tasks management permission is required.")

    members, _ = repository.get_members(db, wedding_id, page=1, limit=100)
    return [
        MembershipResponse.model_validate(member).model_dump(mode="json")
        for member in members
        if member.role in {"ADMIN", "MANAGER"}
    ]


def get_member(
    db: Session,
    user_id: UUID,
    wedding_id: UUID,
    membership_id: UUID,
) -> dict:
    require_admin(db, user_id, wedding_id)

    membership = repository.get_membership(
        db,
        wedding_id,
        membership_id,
    )

    if membership is None:
        raise ApiError(
            404,
            "MEMBER_NOT_FOUND",
            "Organiser membership was not found.",
        )

    return MembershipResponse.model_validate(
        membership
    ).model_dump(mode="json")


def change_member_role(
    db: Session,
    user_id: UUID,
    wedding_id: UUID,
    membership_id: UUID,
    data: ChangeMemberRoleRequest,
) -> dict:
    _, actor = require_admin(db, user_id, wedding_id)

    member = repository.get_membership(
        db,
        wedding_id,
        membership_id,
    )

    if member is None:
        raise ApiError(
            404,
            "MEMBER_NOT_FOUND",
            "Organiser membership was not found.",
        )

    if not member.is_active:
        raise ApiError(
            409,
            "INACTIVE_MEMBER",
            "An inactive member cannot change role.",
        )

    if member.id == actor.id:
        raise ApiError(
            409,
            "SELF_CHANGE_FORBIDDEN",
            "Use the leave endpoint to remove yourself.",
        )

    removing_admin = (
        member.role == "ADMIN"
        and data.role != "ADMIN"
    )

    if (
        removing_admin
        and repository.count_active_admins(db, wedding_id) <= 1
    ):
        raise ApiError(
            409,
            "LAST_ADMIN",
            "The workspace must retain at least one active Admin.",
        )

    member.role = data.role

    db.commit()
    db.refresh(member)

    return MembershipResponse.model_validate(
        member
    ).model_dump(mode="json")


def deactivate_member(
    db: Session,
    user_id: UUID,
    wedding_id: UUID,
    membership_id: UUID,
) -> dict:
    _, actor = require_admin(db, user_id, wedding_id)

    member = repository.get_membership(
        db,
        wedding_id,
        membership_id,
    )

    if member is None:
        raise ApiError(
            404,
            "MEMBER_NOT_FOUND",
            "Organiser membership was not found.",
        )

    if member.id == actor.id:
        raise ApiError(
            409,
            "SELF_REMOVE_FORBIDDEN",
            "Use the leave endpoint to remove yourself.",
        )

    if (
        member.role == "ADMIN"
        and member.is_active
        and repository.count_active_admins(db, wedding_id) <= 1
    ):
        raise ApiError(
            409,
            "LAST_ADMIN",
            "The workspace must retain at least one active Admin.",
        )

    member.is_active = False

    db.commit()
    db.refresh(member)

    return MembershipResponse.model_validate(
        member
    ).model_dump(mode="json")


def leave_workspace(
    db: Session,
    user_id: UUID,
    wedding_id: UUID,
) -> dict:
    _, membership = require_workspace_access(
        db,
        user_id,
        wedding_id,
    )

    if (
        membership.role == "ADMIN"
        and repository.count_active_admins(db, wedding_id) <= 1
    ):
        raise ApiError(
            409,
            "LAST_ADMIN",
            "Another active Admin is required before leaving.",
        )

    membership.is_active = False

    db.commit()
    db.refresh(membership)

    return MembershipResponse.model_validate(
        membership
    ).model_dump(mode="json")


def get_member_permissions(
    db: Session,
    user_id: UUID,
    wedding_id: UUID,
    membership_id: UUID,
) -> dict:
    _, actor = require_workspace_access(
        db,
        user_id,
        wedding_id,
    )

    if actor.role != "ADMIN" and actor.id != membership_id:
        raise ApiError(
            403,
            "ADMIN_REQUIRED",
            "Only an Admin can view another member's permissions.",
        )

    member = repository.get_membership(
        db,
        wedding_id,
        membership_id,
    )

    if member is None or not member.is_active:
        raise ApiError(
            404,
            "MEMBER_NOT_FOUND",
            "Active organiser membership was not found.",
        )

    stored_permissions = repository.get_stored_permissions(
        db,
        member.id,
    )

    return PermissionsResponse(
        membership_id=member.id,
        role=member.role,
        stored_permissions=stored_permissions,
        effective_permissions=effective_permissions(
            member,
            stored_permissions,
        ),
    ).model_dump(mode="json")


def replace_member_permissions(
    db: Session,
    user_id: UUID,
    wedding_id: UUID,
    membership_id: UUID,
    data: ReplacePermissionsRequest,
) -> dict:
    require_admin(db, user_id, wedding_id)

    member = repository.get_membership(
        db,
        wedding_id,
        membership_id,
    )

    if member is None or not member.is_active:
        raise ApiError(
            404,
            "MEMBER_NOT_FOUND",
            "Active organiser membership was not found.",
        )

    if member.role == "ADMIN":
        raise ApiError(
            409,
            "ADMIN_PERMISSIONS_FIXED",
            "Admin permissions are always full access.",
        )

    repository.replace_permissions(
        db,
        member.id,
        data.permissions,
    )

    db.commit()

    return get_member_permissions(
        db,
        user_id,
        wedding_id,
        membership_id,
    )

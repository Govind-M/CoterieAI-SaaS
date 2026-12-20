from uuid import UUID

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.models import (
    IdempotencyRecord,
    ModulePermission,
    Wedding,
    WeddingMembership,
    WeddingSettings,
)


MODULES = (
    "wedding_details",
    "events",
    "tasks",
    "guests",
    "vendors",
    "expenses",
    "gallery",
    "website",
    "activity",
)


def get_active_membership(
    db: Session,
    user_id: UUID,
) -> WeddingMembership | None:
    return db.scalar(
        select(WeddingMembership).where(
            WeddingMembership.user_id == user_id,
            WeddingMembership.is_active.is_(True),
        )
    )


def get_membership(
    db: Session,
    wedding_id: UUID,
    membership_id: UUID,
) -> WeddingMembership | None:
    return db.scalar(
        select(WeddingMembership).where(
            WeddingMembership.id == membership_id,
            WeddingMembership.wedding_id == wedding_id,
        )
    )


def get_active_wedding(
    db: Session,
    wedding_id: UUID,
) -> Wedding | None:
    return db.scalar(
        select(Wedding).where(
            Wedding.id == wedding_id,
            Wedding.status == "ACTIVE",
            Wedding.deleted_at.is_(None),
        )
    )


def get_settings(
    db: Session,
    wedding_id: UUID,
) -> WeddingSettings | None:
    return db.scalar(
        select(WeddingSettings).where(
            WeddingSettings.wedding_id == wedding_id
        )
    )


def get_members(
    db: Session,
    wedding_id: UUID,
    page: int,
    limit: int,
) -> tuple[list[WeddingMembership], int]:
    query = select(WeddingMembership).where(
        WeddingMembership.wedding_id == wedding_id,
        WeddingMembership.is_active.is_(True),
    )

    total = db.scalar(
        select(func.count()).select_from(
            query.subquery()
        )
    ) or 0

    members = db.scalars(
        query.order_by(
            WeddingMembership.joined_at,
            WeddingMembership.id,
        )
        .offset((page - 1) * limit)
        .limit(limit)
    ).all()

    return list(members), total


def count_active_admins(
    db: Session,
    wedding_id: UUID,
) -> int:
    return db.scalar(
        select(func.count()).select_from(WeddingMembership).where(
            WeddingMembership.wedding_id == wedding_id,
            WeddingMembership.is_active.is_(True),
            WeddingMembership.role == "ADMIN",
        )
    ) or 0


def get_stored_permissions(
    db: Session,
    membership_id: UUID,
) -> dict[str, str]:
    rows = db.execute(
        select(
            ModulePermission.module_name,
            ModulePermission.permission_level,
        ).where(
            ModulePermission.membership_id == membership_id
        )
    ).all()

    stored_permissions = {
        module_name: permission_level
        for module_name, permission_level in rows
    }

    return {
        module_name: stored_permissions.get(
            module_name,
            "NO_ACCESS",
        )
        for module_name in MODULES
    }


def replace_permissions(
    db: Session,
    membership_id: UUID,
    permissions: dict[str, str],
) -> None:
    db.execute(
        delete(ModulePermission).where(
            ModulePermission.membership_id == membership_id
        )
    )

    db.add_all(
        [
            ModulePermission(
                membership_id=membership_id,
                module_name=module_name,
                permission_level=permission_level,
            )
            for module_name, permission_level in permissions.items()
        ]
    )


def get_idempotency_record(
    db: Session,
    user_id: UUID,
    idempotency_key: str,
) -> IdempotencyRecord | None:
    return db.scalar(
        select(IdempotencyRecord)
        .where(
            IdempotencyRecord.subject_type == "USER",
            IdempotencyRecord.subject_id == user_id,
            IdempotencyRecord.operation == "WEDDING_CREATION",
            IdempotencyRecord.idempotency_key == idempotency_key,
        )
        .with_for_update()
    )
from datetime import datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    IdempotencyRecord,
    OrganiserInvitation,
    Wedding,
    WeddingMembership,
)


def get_active_wedding_for_update(
    db: Session,
    wedding_id: UUID,
) -> Wedding | None:
    return db.scalar(
        select(Wedding)
        .where(
            Wedding.id == wedding_id,
            Wedding.status == "ACTIVE",
            Wedding.deleted_at.is_(None),
        )
        .with_for_update()
    )


def get_active_membership(
    db: Session,
    user_id: UUID,
    wedding_id: UUID,
) -> WeddingMembership | None:
    return db.scalar(
        select(WeddingMembership).where(
            WeddingMembership.user_id == user_id,
            WeddingMembership.wedding_id == wedding_id,
            WeddingMembership.is_active.is_(True),
        )
    )


def get_any_active_membership(
    db: Session,
    user_id: UUID,
) -> WeddingMembership | None:
    return db.scalar(
        select(WeddingMembership).where(
            WeddingMembership.user_id == user_id,
            WeddingMembership.is_active.is_(True),
        )
    )


def get_invitation(
    db: Session,
    wedding_id: UUID,
    invitation_id: UUID,
) -> OrganiserInvitation | None:
    return db.scalar(
        select(OrganiserInvitation).where(
            OrganiserInvitation.id == invitation_id,
            OrganiserInvitation.wedding_id == wedding_id,
        )
    )


def get_invitation_for_update(
    db: Session,
    wedding_id: UUID,
    invitation_id: UUID,
) -> OrganiserInvitation | None:
    return db.scalar(
        select(OrganiserInvitation)
        .where(
            OrganiserInvitation.id == invitation_id,
            OrganiserInvitation.wedding_id == wedding_id,
        )
        .with_for_update()
    )


def get_invitation_by_id_for_update(
    db: Session,
    invitation_id: UUID,
) -> OrganiserInvitation | None:
    return db.scalar(
        select(OrganiserInvitation)
        .where(OrganiserInvitation.id == invitation_id)
        .with_for_update()
    )


def list_pending_invitations_for_email(
    db: Session,
    email: str,
    now: datetime,
) -> list[tuple[OrganiserInvitation, Wedding]]:
    rows = db.execute(
        select(OrganiserInvitation, Wedding)
        .join(Wedding, Wedding.id == OrganiserInvitation.wedding_id)
        .where(
            func.lower(OrganiserInvitation.email) == email,
            OrganiserInvitation.status == "PENDING",
            OrganiserInvitation.expires_at > now,
            Wedding.status == "ACTIVE",
            Wedding.deleted_at.is_(None),
        )
        .order_by(
            OrganiserInvitation.created_at.desc(),
            OrganiserInvitation.id.desc(),
        )
    ).all()

    return list(rows)


def get_invitation_by_token_hash(
    db: Session,
    token_hash: str,
) -> OrganiserInvitation | None:
    return db.scalar(
        select(OrganiserInvitation).where(
            OrganiserInvitation.invitation_token_hash == token_hash
        )
    )


def get_invitation_by_token_hash_for_update(
    db: Session,
    invitation_id: UUID,
    token_hash: str,
) -> OrganiserInvitation | None:
    return db.scalar(
        select(OrganiserInvitation)
        .where(
            OrganiserInvitation.id == invitation_id,
            OrganiserInvitation.invitation_token_hash == token_hash,
        )
        .with_for_update()
    )


def list_invitations(
    db: Session,
    wedding_id: UUID,
    page: int,
    limit: int,
) -> tuple[list[OrganiserInvitation], int]:
    query = select(OrganiserInvitation).where(
        OrganiserInvitation.wedding_id == wedding_id
    )

    total = db.scalar(
        select(func.count()).select_from(query.subquery())
    ) or 0

    invitations = db.scalars(
        query.order_by(
            OrganiserInvitation.created_at.desc(),
            OrganiserInvitation.id.desc(),
        )
        .offset((page - 1) * limit)
        .limit(limit)
    ).all()

    return list(invitations), total


def count_active_admins(
    db: Session,
    wedding_id: UUID,
) -> int:
    return db.scalar(
        select(func.count())
        .select_from(WeddingMembership)
        .where(
            WeddingMembership.wedding_id == wedding_id,
            WeddingMembership.is_active.is_(True),
            WeddingMembership.role == "ADMIN",
        )
    ) or 0


def count_pending_admin_invitations(
    db: Session,
    wedding_id: UUID,
    now: datetime,
) -> int:
    return db.scalar(
        select(func.count())
        .select_from(OrganiserInvitation)
        .where(
            OrganiserInvitation.wedding_id == wedding_id,
            OrganiserInvitation.intended_role == "ADMIN",
            OrganiserInvitation.status == "PENDING",
            OrganiserInvitation.expires_at > now,
        )
    ) or 0


def has_live_duplicate_invitation(
    db: Session,
    wedding_id: UUID,
    email: str,
    now: datetime,
    excluded_invitation_id: UUID | None = None,
) -> bool:
    query = select(OrganiserInvitation.id).where(
        OrganiserInvitation.wedding_id == wedding_id,
        func.lower(OrganiserInvitation.email) == email,
        OrganiserInvitation.status == "PENDING",
        OrganiserInvitation.expires_at > now,
    )

    if excluded_invitation_id is not None:
        query = query.where(
            OrganiserInvitation.id != excluded_invitation_id
        )

    return db.scalar(query) is not None


def get_idempotency_record(
    db: Session,
    user_id: UUID,
    operation: str,
    idempotency_key: str,
) -> IdempotencyRecord | None:
    return db.scalar(
        select(IdempotencyRecord)
        .where(
            IdempotencyRecord.subject_type == "USER",
            IdempotencyRecord.subject_id == user_id,
            IdempotencyRecord.operation == operation,
            IdempotencyRecord.idempotency_key == idempotency_key,
        )
        .with_for_update()
    )


def add_invitation(
    db: Session,
    invitation: OrganiserInvitation,
) -> None:
    db.add(invitation)


def add_membership(
    db: Session,
    membership: WeddingMembership,
) -> None:
    db.add(membership)


def add_idempotency_record(
    db: Session,
    record: IdempotencyRecord,
) -> None:
    db.add(record)


def delete_idempotency_record(
    db: Session,
    record: IdempotencyRecord,
) -> None:
    db.delete(record)

from datetime import datetime
from uuid import UUID

from sqlalchemy import Boolean, ForeignKey, Index, String, func, text
from sqlalchemy.dialects.postgresql import TIMESTAMP, UUID as PostgreSQLUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


class WeddingMembership(Base):
    __tablename__ = "wedding_memberships"

    id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        primary_key=True,
        server_default=func.gen_random_uuid(),
    )
    wedding_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        ForeignKey("weddings.id", name="fk_wedding_memberships_wedding_id_weddings"),
        nullable=False,
    )
    user_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        nullable=False,
    )
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    joined_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default=text("true"),
    )


Index(
    "uq_wedding_memberships_user_id_active",
    WeddingMembership.__table__.c.user_id,
    unique=True,
    postgresql_where=text("is_active = true"),
)
Index(
    "ix_wedding_memberships_wedding_id_is_active",
    WeddingMembership.__table__.c.wedding_id,
    WeddingMembership.__table__.c.is_active,
)
Index(
    "ix_wedding_memberships_wedding_id_role",
    WeddingMembership.__table__.c.wedding_id,
    WeddingMembership.__table__.c.role,
)
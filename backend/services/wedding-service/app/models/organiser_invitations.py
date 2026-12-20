from datetime import datetime
from uuid import UUID

from sqlalchemy import ForeignKey, Index, String, Text, func
from sqlalchemy.dialects.postgresql import TIMESTAMP, UUID as PostgreSQLUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


class OrganiserInvitation(Base):
    __tablename__ = "organiser_invitations"

    id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        primary_key=True,
        server_default=func.gen_random_uuid(),
    )
    wedding_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        ForeignKey("weddings.id", name="fk_organiser_invitations_wedding_id_weddings"),
        nullable=False,
    )
    invited_by_user_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        nullable=False,
    )
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    intended_role: Mapped[str] = mapped_column(String(20), nullable=False)
    invitation_token_hash: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), nullable=False)
    accepted_at: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True),
        nullable=False,
        server_default=func.now(),
    )


Index(
    "uq_organiser_invitations_token_hash",
    OrganiserInvitation.__table__.c.invitation_token_hash,
    unique=True,
)
Index(
    "ix_organiser_invitations_wedding_id_status",
    OrganiserInvitation.__table__.c.wedding_id,
    OrganiserInvitation.__table__.c.status,
)
Index(
    "ix_organiser_invitations_email_lower_status",
    func.lower(OrganiserInvitation.__table__.c.email),
    OrganiserInvitation.__table__.c.status,
)

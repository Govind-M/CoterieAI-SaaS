from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import ForeignKeyConstraint, Index, String, Text, func, text
from sqlalchemy.dialects.postgresql import TIMESTAMP, UUID as PostgreSQLUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


class GuestInvitationToken(Base):
    __tablename__ = "guest_invitation_tokens"
    __table_args__ = (
        ForeignKeyConstraint(
            ["household_id", "wedding_id"],
            ["guest_households.id", "guest_households.wedding_id"],
            name="fk_guest_invitation_tokens_household",
        ),
    )

    id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True, default=uuid4)
    wedding_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    household_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    token_hash: Mapped[str] = mapped_column(Text, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), nullable=False, server_default=func.now())


Index("uq_guest_invitation_tokens_token_hash", GuestInvitationToken.__table__.c.token_hash, unique=True)
Index("uq_guest_invitation_tokens_household_active", GuestInvitationToken.__table__.c.household_id, unique=True, postgresql_where=text("revoked_at IS NULL"))
Index("ix_guest_invitation_tokens_household_expiry", GuestInvitationToken.__table__.c.household_id, GuestInvitationToken.__table__.c.expires_at)

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import ForeignKeyConstraint, Index, func
from sqlalchemy.dialects.postgresql import TIMESTAMP, UUID as PostgreSQLUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


class HouseholdEventInvitation(Base):
    __tablename__ = "household_event_invitations"
    __table_args__ = (
        ForeignKeyConstraint(
            ["household_id", "wedding_id"],
            ["guest_households.id", "guest_households.wedding_id"],
            name="fk_household_event_invitations_household",
        ),
    )

    id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True, default=uuid4)
    wedding_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    household_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    event_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), nullable=False, server_default=func.now())


Index("uq_household_event_invitations_household_event", HouseholdEventInvitation.__table__.c.household_id, HouseholdEventInvitation.__table__.c.event_id, unique=True)
Index("ix_household_event_invitations_wedding_id_event_id", HouseholdEventInvitation.__table__.c.wedding_id, HouseholdEventInvitation.__table__.c.event_id)

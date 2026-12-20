from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, ForeignKeyConstraint, Index, Integer, String, func
from sqlalchemy.dialects.postgresql import TIMESTAMP, UUID as PostgreSQLUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


class RsvpResponse(Base):
    __tablename__ = "rsvp_responses"
    __table_args__ = (
        CheckConstraint(
            "(response_status = 'PENDING' AND attendee_count IS NULL AND responded_at IS NULL) "
            "OR (response_status = 'ACCEPTED' AND attendee_count IS NOT NULL AND attendee_count >= 1 AND responded_at IS NOT NULL) "
            "OR (response_status = 'DECLINED' AND attendee_count = 0 AND responded_at IS NOT NULL)",
            name="ck_rsvp_responses_status_shape",
        ),
        ForeignKeyConstraint(
            ["household_id", "wedding_id"],
            ["guest_households.id", "guest_households.wedding_id"],
            name="fk_rsvp_responses_household",
        ),
    )

    id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True, default=uuid4)
    wedding_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    household_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    response_status: Mapped[str] = mapped_column(String(20), nullable=False, default="PENDING")
    attendee_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    responded_at: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())


Index("uq_rsvp_responses_wedding_id_household_id", RsvpResponse.__table__.c.wedding_id, RsvpResponse.__table__.c.household_id, unique=True)
Index("ix_rsvp_responses_wedding_id_response_status", RsvpResponse.__table__.c.wedding_id, RsvpResponse.__table__.c.response_status)

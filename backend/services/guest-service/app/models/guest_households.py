from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, Index, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import TIMESTAMP, UUID as PostgreSQLUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


class GuestHousehold(Base):
    __tablename__ = "guest_households"
    __table_args__ = (
        CheckConstraint(
            "NULLIF(BTRIM(email), '') IS NOT NULL OR NULLIF(BTRIM(phone_number), '') IS NOT NULL",
            name="ck_guest_households_contact_present",
        ),
        CheckConstraint(
            "permitted_attendee_count > 0",
            name="ck_guest_households_permitted_attendee_count",
        ),
    )

    id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True, default=uuid4)
    wedding_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    contact_name: Mapped[str] = mapped_column(String(150), nullable=False)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    phone_number: Mapped[str | None] = mapped_column(String(40), nullable=True)
    permitted_attendee_count: Mapped[int] = mapped_column(Integer, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by_user_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())
    deleted_at: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True), nullable=True)


Index("uq_guest_households_id_wedding_id", GuestHousehold.__table__.c.id, GuestHousehold.__table__.c.wedding_id, unique=True)
Index("ix_guest_households_wedding_id_contact_name", GuestHousehold.__table__.c.wedding_id, GuestHousehold.__table__.c.contact_name)
Index("ix_guest_households_wedding_id_deleted_at", GuestHousehold.__table__.c.wedding_id, GuestHousehold.__table__.c.deleted_at)

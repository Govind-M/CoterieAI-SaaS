from datetime import date, datetime
from uuid import UUID, uuid4

from sqlalchemy import ForeignKeyConstraint, Index, String, Text, func, text
from sqlalchemy.dialects.postgresql import DATE, TIMESTAMP, UUID as PostgreSQLUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


class Task(Base):
    __tablename__ = "tasks"
    __table_args__ = (
        ForeignKeyConstraint(
            ["event_id", "wedding_id"],
            ["events.id", "events.wedding_id"],
            name="fk_tasks_event_wedding",
        ),
    )

    id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True, default=uuid4)
    wedding_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    event_id: Mapped[UUID | None] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    due_date: Mapped[date | None] = mapped_column(DATE, nullable=True)
    priority: Mapped[str] = mapped_column(String(10), nullable=False, server_default=text("'MEDIUM'"))
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default=text("'PENDING'"))
    completed_at: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True), nullable=True)
    created_by_user_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())
    deleted_at: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True), nullable=True)


Index("uq_tasks_id_wedding_id", Task.__table__.c.id, Task.__table__.c.wedding_id, unique=True)
Index("ix_tasks_wedding_id_status", Task.__table__.c.wedding_id, Task.__table__.c.status)
Index("ix_tasks_wedding_id_due_date", Task.__table__.c.wedding_id, Task.__table__.c.due_date)
Index("ix_tasks_wedding_id_event_id", Task.__table__.c.wedding_id, Task.__table__.c.event_id)

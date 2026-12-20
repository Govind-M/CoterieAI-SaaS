from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import ForeignKeyConstraint, Index, func
from sqlalchemy.dialects.postgresql import TIMESTAMP, UUID as PostgreSQLUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


class TaskAssignment(Base):
    __tablename__ = "task_assignments"
    __table_args__ = (
        ForeignKeyConstraint(
            ["task_id", "wedding_id"],
            ["tasks.id", "tasks.wedding_id"],
            name="fk_task_assignments_task_wedding",
        ),
    )

    id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True, default=uuid4)
    wedding_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    task_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    user_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    assigned_by_user_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    assigned_at: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), nullable=False, server_default=func.now())


Index("uq_task_assignments_task_id_user_id", TaskAssignment.__table__.c.task_id, TaskAssignment.__table__.c.user_id, unique=True)
Index("ix_task_assignments_wedding_id_user_id", TaskAssignment.__table__.c.wedding_id, TaskAssignment.__table__.c.user_id)

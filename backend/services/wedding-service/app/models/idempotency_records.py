from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, Index, Integer, SmallInteger, String, Text, func, text
from sqlalchemy.dialects.postgresql import JSONB, TIMESTAMP, UUID as PostgreSQLUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


class IdempotencyRecord(Base):
    __tablename__ = "idempotency_records"
    __table_args__ = (
        CheckConstraint(
            "subject_type IN ('USER', 'SERVICE')",
            name="ck_idempotency_records_subject_type",
        ),
        CheckConstraint(
            "notification_state IS NULL OR notification_state IN ('PENDING', 'ENQUEUED')",
            name="ck_idempotency_records_notification_state",
        ),
        CheckConstraint(
            "delivery_attempts IS NULL OR delivery_attempts >= 0",
            name="ck_idempotency_records_delivery_attempts_nonneg",
        ),
    )

    id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        primary_key=True,
        server_default=func.gen_random_uuid(),
    )
    wedding_id: Mapped[UUID | None] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        nullable=True,
    )
    subject_type: Mapped[str] = mapped_column(String(20), nullable=False)
    subject_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        nullable=False,
    )
    operation: Mapped[str] = mapped_column(String(100), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(200), nullable=False)
    request_fingerprint: Mapped[str] = mapped_column(Text, nullable=False)
    response_status: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    response_payload: Mapped[dict] = mapped_column(JSONB, nullable=False)
    notification_state: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True,
    )
    delivery_attempts: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
        server_default=text("0"),
    )
    last_delivery_error_code: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )
    expires_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True),
        nullable=False,
    )


Index(
    "uq_idempotency_records_subject_operation_key",
    IdempotencyRecord.__table__.c.subject_type,
    IdempotencyRecord.__table__.c.subject_id,
    IdempotencyRecord.__table__.c.operation,
    IdempotencyRecord.__table__.c.idempotency_key,
    unique=True,
)
Index(
    "ix_idempotency_records_expires_at",
    IdempotencyRecord.__table__.c.expires_at,
)
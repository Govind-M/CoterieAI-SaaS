from datetime import date, datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, Date, Index, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB, TIMESTAMP, UUID as PostgreSQLUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


class Wedding(Base):
    __tablename__ = "weddings"
    __table_args__ = (
        CheckConstraint(
            """
            (
                date_status = 'CONFIRMED'
                AND wedding_date IS NOT NULL
                AND approximate_start_date IS NULL
                AND approximate_end_date IS NULL
            )
            OR (
                date_status = 'APPROXIMATE'
                AND wedding_date IS NULL
                AND approximate_start_date IS NOT NULL
                AND approximate_end_date IS NOT NULL
                AND approximate_start_date <= approximate_end_date
            )
            OR (
                date_status = 'UNDECIDED'
                AND wedding_date IS NULL
                AND approximate_start_date IS NULL
                AND approximate_end_date IS NULL
            )
            """,
            name="ck_weddings_date_state",
        ),
    )

    id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        primary_key=True,
        server_default=func.gen_random_uuid(),
    )
    slug: Mapped[str] = mapped_column(String(150), nullable=False)
    bride_name: Mapped[str] = mapped_column(String(150), nullable=False)
    groom_name: Mapped[str] = mapped_column(String(150), nullable=False)
    wedding_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    date_status: Mapped[str] = mapped_column(String(20), nullable=False)
    approximate_start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    approximate_end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    welcome_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    primary_location: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    cover_image_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    archived_at: Mapped[datetime | None] = mapped_column(
        TIMESTAMP(timezone=True),
        nullable=True,
    )
    deleted_at: Mapped[datetime | None] = mapped_column(
        TIMESTAMP(timezone=True),
        nullable=True,
    )
    deleted_by_user_id: Mapped[UUID | None] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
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


Index("uq_weddings_slug", Wedding.__table__.c.slug, unique=True)
Index("ix_weddings_status", Wedding.__table__.c.status)
Index("ix_weddings_wedding_date", Wedding.__table__.c.wedding_date)
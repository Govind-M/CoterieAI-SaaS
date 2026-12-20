from datetime import datetime
from uuid import UUID

from sqlalchemy import Boolean, CHAR, ForeignKey, Index, String, func, text
from sqlalchemy.dialects.postgresql import TIMESTAMP, UUID as PostgreSQLUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


class WeddingSettings(Base):
    __tablename__ = "wedding_settings"

    id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        primary_key=True,
        server_default=func.gen_random_uuid(),
    )
    wedding_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        ForeignKey("weddings.id", name="fk_wedding_settings_wedding_id_weddings"),
        nullable=False,
    )
    timezone: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        server_default=text("'Asia/Kolkata'"),
    )
    currency_code: Mapped[str] = mapped_column(
        CHAR(3),
        nullable=False,
        server_default=text("'INR'"),
    )
    date_format: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        server_default=text("'DD_MMM_YYYY'"),
    )
    time_format: Mapped[str] = mapped_column(
        String(5),
        nullable=False,
        server_default=text("'12H'"),
    )
    rsvp_submissions_open: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default=text("true"),
    )
    default_language: Mapped[str] = mapped_column(
        String(10),
        nullable=False,
        server_default=text("'en'"),
    )
    gallery_visibility: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        server_default=text("'LINK_ONLY'"),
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


Index(
    "uq_wedding_settings_wedding_id",
    WeddingSettings.__table__.c.wedding_id,
    unique=True,
)
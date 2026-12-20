"""create event schedules

Revision ID: a8c4f9d1e702
Revises: d4e7f1a9c302
Create Date: 2026-12-17
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "a8c4f9d1e702"
down_revision: Union[str, Sequence[str], None] = "d4e7f1a9c302"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "event_schedules",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("wedding_id", sa.UUID(), nullable=False),
        sa.Column("event_id", sa.UUID(), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("start_at", postgresql.TIMESTAMP(timezone=True), nullable=False),
        sa.Column("end_at", postgresql.TIMESTAMP(timezone=True), nullable=True),
        sa.Column("display_order", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("created_at", postgresql.TIMESTAMP(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", postgresql.TIMESTAMP(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", postgresql.TIMESTAMP(timezone=True), nullable=True),
        sa.CheckConstraint("end_at IS NULL OR end_at > start_at", name="ck_event_schedules_period"),
        sa.ForeignKeyConstraint(["event_id", "wedding_id"], ["planning.events.id", "planning.events.wedding_id"], name="fk_event_schedules_event_wedding"),
        sa.PrimaryKeyConstraint("id"),
        schema="planning",
    )
    op.create_index("ix_event_schedules_event_id_start_at", "event_schedules", ["event_id", "start_at"], unique=False, schema="planning")
    op.create_index("ix_event_schedules_wedding_id_event_id", "event_schedules", ["wedding_id", "event_id"], unique=False, schema="planning")


def downgrade() -> None:
    op.drop_index("ix_event_schedules_wedding_id_event_id", table_name="event_schedules", schema="planning")
    op.drop_index("ix_event_schedules_event_id_start_at", table_name="event_schedules", schema="planning")
    op.drop_table("event_schedules", schema="planning")

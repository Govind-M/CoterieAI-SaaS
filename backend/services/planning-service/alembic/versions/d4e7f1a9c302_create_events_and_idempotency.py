"""create events and idempotency records

Revision ID: d4e7f1a9c302
Revises: c0a1f5e8b7d2
Create Date: 2026-12-16
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "d4e7f1a9c302"
down_revision: Union[str, Sequence[str], None] = "c0a1f5e8b7d2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "events",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("wedding_id", sa.UUID(), nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("start_at", postgresql.TIMESTAMP(timezone=True), nullable=True),
        sa.Column("end_at", postgresql.TIMESTAMP(timezone=True), nullable=True),
        sa.Column("venue_name", sa.String(length=200), nullable=True),
        sa.Column("formatted_address", sa.Text(), nullable=True),
        sa.Column("city", sa.String(length=100), nullable=True),
        sa.Column("state", sa.String(length=100), nullable=True),
        sa.Column("postal_code", sa.String(length=20), nullable=True),
        sa.Column("country_code", sa.String(length=2), nullable=True),
        sa.Column("latitude", sa.Numeric(precision=9, scale=6), nullable=True),
        sa.Column("longitude", sa.Numeric(precision=9, scale=6), nullable=True),
        sa.Column("google_place_id", sa.String(length=255), nullable=True),
        sa.Column("dress_code", sa.String(length=150), nullable=True),
        sa.Column("display_order", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("created_by_user_id", sa.UUID(), nullable=False),
        sa.Column("created_at", postgresql.TIMESTAMP(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", postgresql.TIMESTAMP(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", postgresql.TIMESTAMP(timezone=True), nullable=True),
        sa.CheckConstraint("end_at IS NULL OR start_at IS NULL OR end_at > start_at", name="ck_events_period"),
        sa.PrimaryKeyConstraint("id"),
        schema="planning",
    )
    op.create_index("uq_events_id_wedding_id", "events", ["id", "wedding_id"], unique=True, schema="planning")
    op.create_index("ix_events_wedding_id_start_at", "events", ["wedding_id", "start_at"], unique=False, schema="planning")
    op.create_index("ix_events_wedding_id_deleted_at", "events", ["wedding_id", "deleted_at"], unique=False, schema="planning")
    op.create_table(
        "idempotency_records",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("subject_id", sa.UUID(), nullable=False),
        sa.Column("wedding_id", sa.UUID(), nullable=False),
        sa.Column("operation", sa.String(length=80), nullable=False),
        sa.Column("idempotency_key", sa.String(length=200), nullable=False),
        sa.Column("request_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("response_status", sa.Integer(), nullable=False),
        sa.Column("response_payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("expires_at", postgresql.TIMESTAMP(timezone=True), nullable=False),
        sa.Column("created_at", postgresql.TIMESTAMP(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        schema="planning",
    )
    op.create_index(
        "uq_planning_idempotency_scope",
        "idempotency_records",
        ["subject_id", "wedding_id", "operation", "idempotency_key"],
        unique=True,
        schema="planning",
    )


def downgrade() -> None:
    op.drop_index("uq_planning_idempotency_scope", table_name="idempotency_records", schema="planning")
    op.drop_table("idempotency_records", schema="planning")
    op.drop_index("ix_events_wedding_id_deleted_at", table_name="events", schema="planning")
    op.drop_index("ix_events_wedding_id_start_at", table_name="events", schema="planning")
    op.drop_index("uq_events_id_wedding_id", table_name="events", schema="planning")
    op.drop_table("events", schema="planning")

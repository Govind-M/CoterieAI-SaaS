"""add guest invitation delivery

Revision ID: d3e4f5a6b7c8
Revises: c3b1d7e2f904
Create Date: 2026-12-18
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql


revision: str = "d3e4f5a6b7c8"
down_revision: str | None = "c3b1d7e2f904"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.create_table("guest_invitation_tokens", sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False), sa.Column("wedding_id", postgresql.UUID(as_uuid=True), nullable=False), sa.Column("household_id", postgresql.UUID(as_uuid=True), nullable=False), sa.Column("token_hash", sa.Text(), nullable=False), sa.Column("expires_at", postgresql.TIMESTAMP(timezone=True), nullable=False), sa.Column("revoked_at", postgresql.TIMESTAMP(timezone=True), nullable=True), sa.Column("created_at", postgresql.TIMESTAMP(timezone=True), server_default=sa.text("now()"), nullable=False), sa.ForeignKeyConstraint(["household_id", "wedding_id"], ["guest.guest_households.id", "guest.guest_households.wedding_id"], name="fk_guest_invitation_tokens_household"), sa.PrimaryKeyConstraint("id"), schema="guest")
    op.create_index("uq_guest_invitation_tokens_token_hash", "guest_invitation_tokens", ["token_hash"], unique=True, schema="guest")
    op.create_index("uq_guest_invitation_tokens_household_active", "guest_invitation_tokens", ["household_id"], unique=True, schema="guest", postgresql_where=sa.text("revoked_at IS NULL"))
    op.create_index("ix_guest_invitation_tokens_household_expiry", "guest_invitation_tokens", ["household_id", "expires_at"], schema="guest")
    op.create_table("idempotency_records", sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False), sa.Column("wedding_id", postgresql.UUID(as_uuid=True), nullable=False), sa.Column("household_id", postgresql.UUID(as_uuid=True), nullable=False), sa.Column("requested_by_user_id", postgresql.UUID(as_uuid=True), nullable=False), sa.Column("operation", sa.String(length=60), nullable=False), sa.Column("idempotency_key", sa.String(length=200), nullable=False), sa.Column("request_hash", sa.Text(), nullable=False), sa.Column("response_payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False), sa.Column("notification_state", sa.String(length=20), nullable=True), sa.Column("delivery_attempts", sa.Integer(), nullable=False), sa.Column("last_delivery_error_code", sa.String(length=100), nullable=True), sa.Column("created_at", postgresql.TIMESTAMP(timezone=True), server_default=sa.text("now()"), nullable=False), sa.Column("updated_at", postgresql.TIMESTAMP(timezone=True), server_default=sa.text("now()"), nullable=False), sa.Column("expires_at", postgresql.TIMESTAMP(timezone=True), nullable=False), sa.PrimaryKeyConstraint("id"), schema="guest")
    op.create_index("uq_guest_idempotency_operation_key", "idempotency_records", ["requested_by_user_id", "operation", "idempotency_key"], unique=True, schema="guest")
    op.create_index("ix_guest_idempotency_notification_state", "idempotency_records", ["notification_state", "created_at"], schema="guest")


def downgrade() -> None:
    op.drop_index("ix_guest_idempotency_notification_state", table_name="idempotency_records", schema="guest")
    op.drop_index("uq_guest_idempotency_operation_key", table_name="idempotency_records", schema="guest")
    op.drop_table("idempotency_records", schema="guest")
    op.drop_index("ix_guest_invitation_tokens_household_expiry", table_name="guest_invitation_tokens", schema="guest")
    op.drop_index("uq_guest_invitation_tokens_household_active", table_name="guest_invitation_tokens", schema="guest")
    op.drop_index("uq_guest_invitation_tokens_token_hash", table_name="guest_invitation_tokens", schema="guest")
    op.drop_table("guest_invitation_tokens", schema="guest")

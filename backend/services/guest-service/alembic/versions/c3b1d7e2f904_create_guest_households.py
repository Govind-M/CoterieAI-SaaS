"""create guest households

Revision ID: c3b1d7e2f904
Revises:
Create Date: 2026-12-18
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql


revision: str = "c3b1d7e2f904"
down_revision: str | None = None
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "guest_households",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("wedding_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("contact_name", sa.String(length=150), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=True),
        sa.Column("phone_number", sa.String(length=40), nullable=True),
        sa.Column("permitted_attendee_count", sa.Integer(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_by_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", postgresql.TIMESTAMP(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", postgresql.TIMESTAMP(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", postgresql.TIMESTAMP(timezone=True), nullable=True),
        sa.CheckConstraint("NULLIF(BTRIM(email), '') IS NOT NULL OR NULLIF(BTRIM(phone_number), '') IS NOT NULL", name="ck_guest_households_contact_present"),
        sa.CheckConstraint("permitted_attendee_count > 0", name="ck_guest_households_permitted_attendee_count"),
        sa.PrimaryKeyConstraint("id"),
        schema="guest",
    )
    op.create_index("uq_guest_households_id_wedding_id", "guest_households", ["id", "wedding_id"], unique=True, schema="guest")
    op.create_index("ix_guest_households_wedding_id_contact_name", "guest_households", ["wedding_id", "contact_name"], schema="guest")
    op.create_index("ix_guest_households_wedding_id_deleted_at", "guest_households", ["wedding_id", "deleted_at"], schema="guest")

    op.create_table(
        "household_event_invitations",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("wedding_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("household_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("event_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", postgresql.TIMESTAMP(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["household_id", "wedding_id"], ["guest.guest_households.id", "guest.guest_households.wedding_id"], name="fk_household_event_invitations_household"),
        sa.PrimaryKeyConstraint("id"),
        schema="guest",
    )
    op.create_index("uq_household_event_invitations_household_event", "household_event_invitations", ["household_id", "event_id"], unique=True, schema="guest")
    op.create_index("ix_household_event_invitations_wedding_id_event_id", "household_event_invitations", ["wedding_id", "event_id"], schema="guest")

    op.create_table(
        "rsvp_responses",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("wedding_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("household_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("response_status", sa.String(length=20), nullable=False),
        sa.Column("attendee_count", sa.Integer(), nullable=True),
        sa.Column("responded_at", postgresql.TIMESTAMP(timezone=True), nullable=True),
        sa.Column("created_at", postgresql.TIMESTAMP(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", postgresql.TIMESTAMP(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("(response_status = 'PENDING' AND attendee_count IS NULL AND responded_at IS NULL) OR (response_status = 'ACCEPTED' AND attendee_count IS NOT NULL AND attendee_count >= 1 AND responded_at IS NOT NULL) OR (response_status = 'DECLINED' AND attendee_count = 0 AND responded_at IS NOT NULL)", name="ck_rsvp_responses_status_shape"),
        sa.ForeignKeyConstraint(["household_id", "wedding_id"], ["guest.guest_households.id", "guest.guest_households.wedding_id"], name="fk_rsvp_responses_household"),
        sa.PrimaryKeyConstraint("id"),
        schema="guest",
    )
    op.create_index("uq_rsvp_responses_wedding_id_household_id", "rsvp_responses", ["wedding_id", "household_id"], unique=True, schema="guest")
    op.create_index("ix_rsvp_responses_wedding_id_response_status", "rsvp_responses", ["wedding_id", "response_status"], schema="guest")


def downgrade() -> None:
    op.drop_index("ix_rsvp_responses_wedding_id_response_status", table_name="rsvp_responses", schema="guest")
    op.drop_index("uq_rsvp_responses_wedding_id_household_id", table_name="rsvp_responses", schema="guest")
    op.drop_table("rsvp_responses", schema="guest")
    op.drop_index("ix_household_event_invitations_wedding_id_event_id", table_name="household_event_invitations", schema="guest")
    op.drop_index("uq_household_event_invitations_household_event", table_name="household_event_invitations", schema="guest")
    op.drop_table("household_event_invitations", schema="guest")
    op.drop_index("ix_guest_households_wedding_id_deleted_at", table_name="guest_households", schema="guest")
    op.drop_index("ix_guest_households_wedding_id_contact_name", table_name="guest_households", schema="guest")
    op.drop_index("uq_guest_households_id_wedding_id", table_name="guest_households", schema="guest")
    op.drop_table("guest_households", schema="guest")

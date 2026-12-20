"""add organiser invitations

Revision ID: a1f7e2b9c4d3
Revises: ee0c5d295c81
Create Date: 2026-12-13
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "a1f7e2b9c4d3"
down_revision: Union[str, Sequence[str], None] = "ee0c5d295c81"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "organiser_invitations",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("wedding_id", sa.UUID(), nullable=False),
        sa.Column("invited_by_user_id", sa.UUID(), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("intended_role", sa.String(length=20), nullable=False),
        sa.Column("invitation_token_hash", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("expires_at", postgresql.TIMESTAMP(timezone=True), nullable=False),
        sa.Column("accepted_at", postgresql.TIMESTAMP(timezone=True), nullable=True),
        sa.Column("created_at", postgresql.TIMESTAMP(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["wedding_id"], ["wedding.weddings.id"], name="fk_organiser_invitations_wedding_id_weddings"),
        sa.PrimaryKeyConstraint("id"),
        schema="wedding",
    )
    op.create_index("uq_organiser_invitations_token_hash", "organiser_invitations", ["invitation_token_hash"], unique=True, schema="wedding")
    op.create_index("ix_organiser_invitations_wedding_id_status", "organiser_invitations", ["wedding_id", "status"], unique=False, schema="wedding")
    op.create_index("ix_organiser_invitations_email_lower_status", "organiser_invitations", [sa.text("lower(email)"), "status"], unique=False, schema="wedding")


def downgrade() -> None:
    op.drop_index("ix_organiser_invitations_email_lower_status", table_name="organiser_invitations", schema="wedding")
    op.drop_index("ix_organiser_invitations_wedding_id_status", table_name="organiser_invitations", schema="wedding")
    op.drop_index("uq_organiser_invitations_token_hash", table_name="organiser_invitations", schema="wedding")
    op.drop_table("organiser_invitations", schema="wedding")

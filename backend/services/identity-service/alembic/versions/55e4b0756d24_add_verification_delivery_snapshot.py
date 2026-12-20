"""add verification delivery snapshot

Revision ID: 55e4b0756d24
Revises: f108451811d4
Create Date: 2026-12-09 15:44:57.160352
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "55e4b0756d24"
down_revision: Union[str, Sequence[str], None] = "f108451811d4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "email_verification_tokens",
        sa.Column("key_id", sa.String(length=50), nullable=True),
    )
    op.add_column(
        "email_verification_tokens",
        sa.Column("delivery_snapshot", sa.JSON(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("email_verification_tokens", "delivery_snapshot")
    op.drop_column("email_verification_tokens", "key_id")
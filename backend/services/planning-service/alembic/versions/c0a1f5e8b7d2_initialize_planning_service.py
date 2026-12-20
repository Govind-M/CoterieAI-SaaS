"""initialize planning service

Revision ID: c0a1f5e8b7d2
Revises:
Create Date: 2026-12-16
"""

from typing import Sequence, Union


revision: str = "c0a1f5e8b7d2"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Record the initial Planning Service migration baseline."""


def downgrade() -> None:
    """The baseline does not create domain tables to remove."""

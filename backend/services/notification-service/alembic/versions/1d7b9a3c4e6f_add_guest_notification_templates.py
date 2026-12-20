"""add guest notification templates

Revision ID: 1d7b9a3c4e6f
Revises: 9c90aa6bd0ce
Create Date: 2026-12-19 00:00:00.000000
"""

from typing import Sequence, Union

from alembic import op


revision: str = "1d7b9a3c4e6f"
down_revision: Union[str, Sequence[str], None] = "9c90aa6bd0ce"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_constraint(
        "ck_notification_jobs_template_key",
        "notification_jobs",
        type_="check",
    )
    op.create_check_constraint(
        "ck_notification_jobs_template_key",
        "notification_jobs",
        (
            "template_key IN ("
            "'EMAIL_VERIFICATION', "
            "'PASSWORD_RESET', "
            "'ORGANISER_INVITATION', "
            "'GUEST_INVITATION', "
            "'RSVP_CONFIRMATION'"
            ")"
        ),
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_notification_jobs_template_key",
        "notification_jobs",
        type_="check",
    )
    op.create_check_constraint(
        "ck_notification_jobs_template_key",
        "notification_jobs",
        (
            "template_key IN ("
            "'EMAIL_VERIFICATION', "
            "'PASSWORD_RESET', "
            "'ORGANISER_INVITATION'"
            ")"
        ),
    )

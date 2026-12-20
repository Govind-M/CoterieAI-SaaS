"""add organiser invitation notification template

Revision ID: 9c90aa6bd0ce
Revises: d233804f4f89
Create Date: 2026-12-15 08:50:36.321146
"""

from typing import Sequence, Union

from alembic import op


revision: str = "9c90aa6bd0ce"
down_revision: Union[str, Sequence[str], None] = "d233804f4f89"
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
            "'ORGANISER_INVITATION'"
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
        "template_key IN ('EMAIL_VERIFICATION', 'PASSWORD_RESET')",
    )
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "f108451811d4"
down_revision: Union[str, Sequence[str], None] = "5e262b1b1fd5"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "refresh_sessions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_refresh_sessions_token_hash"),
        "refresh_sessions",
        ["token_hash"],
        unique=True,
    )
    op.create_index(
        op.f("ix_refresh_sessions_user_id"),
        "refresh_sessions",
        ["user_id"],
        unique=False,
    )
    op.drop_constraint("ck_users_account_status", "users", type_="check")
    op.create_check_constraint(
        "ck_users_account_status",
        "users",
        "account_status IN ('ACTIVE', 'SUSPENDED', 'DELETED')",
    )


def downgrade() -> None:
    op.drop_constraint("ck_users_account_status", "users", type_="check")
    op.create_check_constraint(
        "ck_users_account_status",
        "users",
        "account_status IN ('ACTIVE', 'SUSPENDED')",
    )
    op.drop_index(
        op.f("ix_refresh_sessions_user_id"),
        table_name="refresh_sessions",
    )
    op.drop_index(
        op.f("ix_refresh_sessions_token_hash"),
        table_name="refresh_sessions",
    )
    op.drop_table("refresh_sessions")
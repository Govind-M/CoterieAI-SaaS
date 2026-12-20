"""create tasks and task assignments

Revision ID: b9d2e7a4f103
Revises: a8c4f9d1e702
Create Date: 2026-12-17
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "b9d2e7a4f103"
down_revision: Union[str, Sequence[str], None] = "a8c4f9d1e702"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "tasks",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("wedding_id", sa.UUID(), nullable=False),
        sa.Column("event_id", sa.UUID(), nullable=True),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("due_date", sa.Date(), nullable=True),
        sa.Column("priority", sa.String(length=10), server_default=sa.text("'MEDIUM'"), nullable=False),
        sa.Column("status", sa.String(length=20), server_default=sa.text("'PENDING'"), nullable=False),
        sa.Column("completed_at", postgresql.TIMESTAMP(timezone=True), nullable=True),
        sa.Column("created_by_user_id", sa.UUID(), nullable=False),
        sa.Column("created_at", postgresql.TIMESTAMP(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", postgresql.TIMESTAMP(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", postgresql.TIMESTAMP(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["event_id", "wedding_id"], ["planning.events.id", "planning.events.wedding_id"], name="fk_tasks_event_wedding"),
        sa.PrimaryKeyConstraint("id"),
        schema="planning",
    )
    op.create_index("uq_tasks_id_wedding_id", "tasks", ["id", "wedding_id"], unique=True, schema="planning")
    op.create_index("ix_tasks_wedding_id_status", "tasks", ["wedding_id", "status"], unique=False, schema="planning")
    op.create_index("ix_tasks_wedding_id_due_date", "tasks", ["wedding_id", "due_date"], unique=False, schema="planning")
    op.create_index("ix_tasks_wedding_id_event_id", "tasks", ["wedding_id", "event_id"], unique=False, schema="planning")
    op.create_table(
        "task_assignments",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("wedding_id", sa.UUID(), nullable=False),
        sa.Column("task_id", sa.UUID(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("assigned_by_user_id", sa.UUID(), nullable=False),
        sa.Column("assigned_at", postgresql.TIMESTAMP(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["task_id", "wedding_id"], ["planning.tasks.id", "planning.tasks.wedding_id"], name="fk_task_assignments_task_wedding"),
        sa.PrimaryKeyConstraint("id"),
        schema="planning",
    )
    op.create_index("uq_task_assignments_task_id_user_id", "task_assignments", ["task_id", "user_id"], unique=True, schema="planning")
    op.create_index("ix_task_assignments_wedding_id_user_id", "task_assignments", ["wedding_id", "user_id"], unique=False, schema="planning")


def downgrade() -> None:
    op.drop_index("ix_task_assignments_wedding_id_user_id", table_name="task_assignments", schema="planning")
    op.drop_index("uq_task_assignments_task_id_user_id", table_name="task_assignments", schema="planning")
    op.drop_table("task_assignments", schema="planning")
    op.drop_index("ix_tasks_wedding_id_event_id", table_name="tasks", schema="planning")
    op.drop_index("ix_tasks_wedding_id_due_date", table_name="tasks", schema="planning")
    op.drop_index("ix_tasks_wedding_id_status", table_name="tasks", schema="planning")
    op.drop_index("uq_tasks_id_wedding_id", table_name="tasks", schema="planning")
    op.drop_table("tasks", schema="planning")

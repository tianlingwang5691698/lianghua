"""add daily plan outcomes

Revision ID: 0008
Revises: 0007
Create Date: 2026-05-03
"""

from alembic import op
import sqlalchemy as sa


revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("daily_plan_items", sa.Column("execution_status", sa.String(length=16), nullable=False, server_default="unreviewed"))
    op.add_column("daily_plan_items", sa.Column("outcome_status", sa.String(length=16), nullable=False, server_default="unreviewed"))
    op.add_column("daily_plan_items", sa.Column("outcome_return", sa.Float(), nullable=True))
    op.add_column("daily_plan_items", sa.Column("outcome_note", sa.Text(), nullable=True))
    op.create_index("ix_daily_plan_items_execution_status", "daily_plan_items", ["execution_status"])
    op.create_index("ix_daily_plan_items_outcome_status", "daily_plan_items", ["outcome_status"])


def downgrade() -> None:
    op.drop_index("ix_daily_plan_items_outcome_status", table_name="daily_plan_items")
    op.drop_index("ix_daily_plan_items_execution_status", table_name="daily_plan_items")
    op.drop_column("daily_plan_items", "outcome_note")
    op.drop_column("daily_plan_items", "outcome_return")
    op.drop_column("daily_plan_items", "outcome_status")
    op.drop_column("daily_plan_items", "execution_status")

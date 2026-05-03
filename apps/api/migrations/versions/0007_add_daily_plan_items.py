"""add daily plan items

Revision ID: 0007
Revises: 0006
Create Date: 2026-05-03
"""

from alembic import op
import sqlalchemy as sa


revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "daily_plan_items",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("plan_date", sa.String(length=16), nullable=False),
        sa.Column("symbol", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False, server_default=""),
        sa.Column("action", sa.String(length=64), nullable=False),
        sa.Column("strategy", sa.String(length=64), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False, server_default=""),
        sa.Column("source", sa.String(length=32), nullable=False, server_default="daily_plan"),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="pending"),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("plan_date", "symbol", "action", "strategy", name="uq_daily_plan_item_identity"),
    )
    op.create_index("ix_daily_plan_items_plan_date", "daily_plan_items", ["plan_date"])
    op.create_index("ix_daily_plan_items_symbol", "daily_plan_items", ["symbol"])
    op.create_index("ix_daily_plan_items_action", "daily_plan_items", ["action"])
    op.create_index("ix_daily_plan_items_strategy", "daily_plan_items", ["strategy"])
    op.create_index("ix_daily_plan_items_source", "daily_plan_items", ["source"])
    op.create_index("ix_daily_plan_items_status", "daily_plan_items", ["status"])


def downgrade() -> None:
    op.drop_index("ix_daily_plan_items_status", table_name="daily_plan_items")
    op.drop_index("ix_daily_plan_items_source", table_name="daily_plan_items")
    op.drop_index("ix_daily_plan_items_strategy", table_name="daily_plan_items")
    op.drop_index("ix_daily_plan_items_action", table_name="daily_plan_items")
    op.drop_index("ix_daily_plan_items_symbol", table_name="daily_plan_items")
    op.drop_index("ix_daily_plan_items_plan_date", table_name="daily_plan_items")
    op.drop_table("daily_plan_items")

"""add paper run metrics

Revision ID: 0004
Revises: 0003
Create Date: 2026-04-27
"""
from alembic import op
import sqlalchemy as sa

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("paper_run_results", sa.Column("return_rate", sa.Numeric(18, 6), nullable=False, server_default="0"))
    op.add_column(
        "paper_run_results",
        sa.Column("filled_order_count", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "paper_run_results",
        sa.Column("rejected_order_count", sa.Integer(), nullable=False, server_default="0"),
    )


def downgrade() -> None:
    op.drop_column("paper_run_results", "rejected_order_count")
    op.drop_column("paper_run_results", "filled_order_count")
    op.drop_column("paper_run_results", "return_rate")

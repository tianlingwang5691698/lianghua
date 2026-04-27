"""add paper run results

Revision ID: 0003
Revises: 0002
Create Date: 2026-04-27
"""
from alembic import op
import sqlalchemy as sa

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "paper_run_results",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("strategy", sa.String(length=64), nullable=False),
        sa.Column("symbol", sa.String(length=32), nullable=False),
        sa.Column("initial_cash", sa.Numeric(18, 4), nullable=False),
        sa.Column("final_cash", sa.Numeric(18, 4), nullable=False),
        sa.Column("order_count", sa.Integer(), nullable=False),
        sa.Column("position_count", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_paper_run_results_status", "paper_run_results", ["status"])
    op.create_index("ix_paper_run_results_strategy", "paper_run_results", ["strategy"])
    op.create_index("ix_paper_run_results_symbol", "paper_run_results", ["symbol"])


def downgrade() -> None:
    op.drop_index("ix_paper_run_results_symbol", table_name="paper_run_results")
    op.drop_index("ix_paper_run_results_strategy", table_name="paper_run_results")
    op.drop_index("ix_paper_run_results_status", table_name="paper_run_results")
    op.drop_table("paper_run_results")

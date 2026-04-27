"""add paper run evaluation

Revision ID: 0005
Revises: 0004
Create Date: 2026-04-27
"""
from alembic import op
import sqlalchemy as sa

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "paper_run_results",
        sa.Column("evaluation_status", sa.String(length=16), nullable=False, server_default="pending"),
    )
    op.add_column("paper_run_results", sa.Column("evaluation_reason", sa.Text(), nullable=True))
    op.create_index("ix_paper_run_results_evaluation_status", "paper_run_results", ["evaluation_status"])


def downgrade() -> None:
    op.drop_index("ix_paper_run_results_evaluation_status", table_name="paper_run_results")
    op.drop_column("paper_run_results", "evaluation_reason")
    op.drop_column("paper_run_results", "evaluation_status")

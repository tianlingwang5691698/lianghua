"""add research events

Revision ID: 0006
Revises: 0005
Create Date: 2026-05-03
"""

from alembic import op
import sqlalchemy as sa


revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "research_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("symbol", sa.String(length=32), nullable=False),
        sa.Column("type", sa.String(length=16), nullable=False),
        sa.Column("source", sa.String(length=32), nullable=False),
        sa.Column("title", sa.String(length=512), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False, server_default=""),
        sa.Column("published_at", sa.String(length=16), nullable=False),
        sa.Column("sentiment", sa.Float(), nullable=False, server_default="0"),
        sa.Column("impact", sa.Float(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("symbol", "type", "source", "published_at", "title", name="uq_research_event_identity"),
    )
    op.create_index("ix_research_events_symbol", "research_events", ["symbol"])
    op.create_index("ix_research_events_type", "research_events", ["type"])
    op.create_index("ix_research_events_source", "research_events", ["source"])
    op.create_index("ix_research_events_published_at", "research_events", ["published_at"])


def downgrade() -> None:
    op.drop_index("ix_research_events_published_at", table_name="research_events")
    op.drop_index("ix_research_events_source", table_name="research_events")
    op.drop_index("ix_research_events_type", table_name="research_events")
    op.drop_index("ix_research_events_symbol", table_name="research_events")
    op.drop_table("research_events")

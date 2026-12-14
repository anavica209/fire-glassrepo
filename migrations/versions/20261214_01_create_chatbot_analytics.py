"""Create chatbot turn analytics.

Revision ID: 20261214_01
Revises: 20261130_01
Create Date: 2026-12-14
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "20261214_01"
down_revision: Union[str, None] = "20261130_01"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "chatbot_turn_events",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("prompt", sa.Text(), nullable=False),
        sa.Column("answer", sa.Text(), nullable=False),
        sa.Column("context_found", sa.Boolean(), nullable=False),
        sa.Column("context_passage_count", sa.Integer(), nullable=False),
        sa.Column("context_precision", sa.Float(), nullable=True),
        sa.Column("context_passage_metrics", sa.JSON(), nullable=False),
        sa.Column("input_tokens", sa.Integer(), nullable=True),
        sa.Column("output_tokens", sa.Integer(), nullable=True),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "context_passage_count >= 0",
            name="context_passage_count_nonnegative",
        ),
        sa.CheckConstraint(
            "input_tokens IS NULL OR input_tokens >= 0",
            name="input_tokens_nonnegative",
        ),
        sa.CheckConstraint(
            "output_tokens IS NULL OR output_tokens >= 0",
            name="output_tokens_nonnegative",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_chatbot_turn_events_recorded_at",
        "chatbot_turn_events",
        ["recorded_at"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_chatbot_turn_events_recorded_at",
        table_name="chatbot_turn_events",
    )
    op.drop_table("chatbot_turn_events")

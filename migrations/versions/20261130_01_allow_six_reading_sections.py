"""Allow tracking all six reading flow sections.

Revision ID: 20261130_01
Revises: 20261113_01
Create Date: 2026-11-30
"""
from typing import Sequence, Union

from alembic import op

revision: str = "20261130_01"
down_revision: Union[str, None] = "20261113_01"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_constraint("section_range", "section_time_events", type_="check")
    op.create_check_constraint(
        "section_range",
        "section_time_events",
        "section BETWEEN 1 AND 6",
    )


def downgrade() -> None:
    op.drop_constraint("section_range", "section_time_events", type_="check")
    op.create_check_constraint(
        "section_range",
        "section_time_events",
        "section BETWEEN 1 AND 5",
    )

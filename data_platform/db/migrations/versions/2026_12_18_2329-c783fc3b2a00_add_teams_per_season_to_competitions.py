"""add teams_per_season to competitions

The simulator needs the league size to work out the remaining fixtures, and it
must read it from the database contract, not from data_platform's reference
files. Nullable: the next `load` fills it from data_platform/reference/.

Revision ID: c783fc3b2a00
Revises: 60b3cbbc4b46
Create Date: 2026-12-18 23:29:04.978962
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "c783fc3b2a00"
down_revision: str | Sequence[str] | None = "60b3cbbc4b46"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "competitions",
        sa.Column(
            "teams_per_season",
            sa.SmallInteger(),
            nullable=True,
            comment="League size (double round-robin); NULL if the format is not a fixed league",
        ),
    )
    # Added by hand: autogenerate does not detect new CHECK constraints.
    op.create_check_constraint(
        op.f("ck_competitions_teams_per_season_valid"),
        "competitions",
        "teams_per_season >= 2",
    )


def downgrade() -> None:
    op.drop_constraint(op.f("ck_competitions_teams_per_season_valid"), "competitions")
    op.drop_column("competitions", "teams_per_season")

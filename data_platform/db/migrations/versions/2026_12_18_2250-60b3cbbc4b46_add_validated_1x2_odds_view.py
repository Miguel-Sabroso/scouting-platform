"""add validated 1x2 odds view

One row per match and bookmaker with home/draw/away closing odds, the
bookmaker margin (overround) and the implied probabilities with that margin
removed. Matches whose odds imply an impossible margin (source errors) are left
out; the raw rows stay untouched in match_odds.

Revision ID: 60b3cbbc4b46
Revises: d793b5d4b962
Create Date: 2026-12-18 22:50:45.810461
"""

from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "60b3cbbc4b46"
down_revision: str | Sequence[str] | None = "d793b5d4b962"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# A real bookmaker margin is above 0% (overround > 1) and, for these leagues,
# far below 15%. Pinnacle averages 2.7% and the market average 6.1%
# (docs/sources_audit.md); anything outside the range is a data error.
MIN_OVERROUND = 1.0
MAX_OVERROUND = 1.15

VIEW = f"""
CREATE VIEW match_odds_1x2_valid AS
WITH pivoted AS (
    SELECT
        match_id,
        bookmaker,
        MAX(price) FILTER (WHERE outcome = 'home') AS home,
        MAX(price) FILTER (WHERE outcome = 'draw') AS draw,
        MAX(price) FILTER (WHERE outcome = 'away') AS away
    FROM match_odds
    WHERE market = '1x2'
    GROUP BY match_id, bookmaker
),
with_overround AS (
    SELECT *, 1 / home + 1 / draw + 1 / away AS overround
    FROM pivoted
    WHERE home IS NOT NULL AND draw IS NOT NULL AND away IS NOT NULL
)
SELECT
    match_id,
    bookmaker,
    home,
    draw,
    away,
    overround,
    (1 / home) / overround AS prob_home,
    (1 / draw) / overround AS prob_draw,
    (1 / away) / overround AS prob_away
FROM with_overround
WHERE overround BETWEEN {MIN_OVERROUND} AND {MAX_OVERROUND}
"""


def upgrade() -> None:
    op.execute(VIEW)


def downgrade() -> None:
    op.execute("DROP VIEW match_odds_1x2_valid")

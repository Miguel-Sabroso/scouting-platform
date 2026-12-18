"""Canonical database schema (SQLAlchemy Core). Source of truth for migrations.

Every change here needs an Alembic migration (`alembic revision --autogenerate`)
and an update of docs/data_model.md, which is the contract other modules read.

Rules live in the database too (CHECK constraints), not only in Python: whatever
code loads data in the future, impossible values cannot get in.
"""

from sqlalchemy import (
    CheckConstraint,
    Column,
    Date,
    Float,
    ForeignKey,
    Index,
    MetaData,
    SmallInteger,
    String,
    Table,
    Time,
    UniqueConstraint,
)

# Deterministic constraint names: Alembic needs names to alter or drop
# constraints later, and Postgres' auto-generated names are not predictable.
NAMING_CONVENTION = {
    "ix": "ix_%(table_name)s_%(column_0_N_name)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}

metadata = MetaData(naming_convention=NAMING_CONVENTION)

SLUG_PATTERN = "^[a-z0-9]+(-[a-z0-9]+)*$"

competitions = Table(
    "competitions",
    metadata,
    Column("competition_id", String, primary_key=True, comment="Our code, e.g. 'ES1'"),
    Column("name", String, nullable=False),
    Column("country", String, nullable=False, comment="ISO 3166-1 alpha-2, e.g. 'ES'"),
    Column("tier", SmallInteger, nullable=False, comment="1 = top division"),
    Column(
        "data_level",
        String,
        nullable=False,
        comment="'complete' (events, xG), 'intermediate' or 'basic' (match reports)",
    ),
    Column(
        "teams_per_season",
        SmallInteger,
        nullable=True,
        comment="League size (double round-robin); NULL if the format is not a fixed league",
    ),
    CheckConstraint("tier >= 1", name="tier_positive"),
    CheckConstraint("teams_per_season >= 2", name="teams_per_season_valid"),
    CheckConstraint("data_level IN ('complete', 'intermediate', 'basic')", name="data_level_valid"),
)

teams = Table(
    "teams",
    metadata,
    Column("team_id", String, primary_key=True, comment="Readable slug, e.g. 'real-madrid'"),
    Column("name", String, nullable=False),
    Column(
        "parent_team_id",
        String,
        ForeignKey("teams.team_id"),
        nullable=True,
        comment="First team of a reserve side",
    ),
    CheckConstraint(f"team_id ~ '{SLUG_PATTERN}'", name="team_id_slug"),
    CheckConstraint("parent_team_id IS NULL OR parent_team_id <> team_id", name="not_own_parent"),
)

team_aliases = Table(
    "team_aliases",
    metadata,
    Column("source", String, primary_key=True),
    Column("alias", String, primary_key=True, comment="Team name as the source writes it"),
    Column("team_id", String, ForeignKey("teams.team_id"), nullable=False),
)

matches = Table(
    "matches",
    metadata,
    Column(
        "match_id",
        String,
        primary_key=True,
        comment="Deterministic: '<competition>-<season>-<home>-<away>'",
    ),
    Column("competition_id", String, ForeignKey("competitions.competition_id"), nullable=False),
    Column("season", SmallInteger, nullable=False, comment="Start year: 2025 = 2025/26"),
    Column("match_date", Date, nullable=False),
    Column("kickoff_time", Time, nullable=True, comment="Local time, when the source gives it"),
    Column("home_team_id", String, ForeignKey("teams.team_id"), nullable=False),
    Column("away_team_id", String, ForeignKey("teams.team_id"), nullable=False),
    Column("status", String, nullable=False, comment="'scheduled' or 'played'"),
    Column("home_goals", SmallInteger, nullable=True),
    Column("away_goals", SmallInteger, nullable=True),
    Column("home_goals_ht", SmallInteger, nullable=True),
    Column("away_goals_ht", SmallInteger, nullable=True),
    Column("source", String, nullable=False, comment="Source the match row was loaded from"),
    UniqueConstraint("competition_id", "season", "home_team_id", "away_team_id"),
    CheckConstraint("season BETWEEN 1900 AND 2100", name="season_range"),
    CheckConstraint("home_team_id <> away_team_id", name="distinct_teams"),
    CheckConstraint("status IN ('scheduled', 'played')", name="status_valid"),
    CheckConstraint(
        "(status = 'played' AND home_goals IS NOT NULL AND away_goals IS NOT NULL)"
        " OR (status = 'scheduled' AND home_goals IS NULL AND away_goals IS NULL)",
        name="goals_match_status",
    ),
    CheckConstraint(
        "home_goals >= 0 AND away_goals >= 0 AND home_goals_ht >= 0 AND away_goals_ht >= 0",
        name="goals_non_negative",
    ),
    CheckConstraint(
        "home_goals_ht <= home_goals AND away_goals_ht <= away_goals",
        name="half_time_not_above_full_time",
    ),
)
Index(None, matches.c.competition_id, matches.c.season, matches.c.match_date)

match_team_stats = Table(
    "match_team_stats",
    metadata,
    Column(
        "match_id",
        String,
        ForeignKey("matches.match_id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column("team_id", String, ForeignKey("teams.team_id"), primary_key=True),
    Column("side", String, nullable=False, comment="'home' or 'away'"),
    Column("shots", SmallInteger, nullable=True),
    Column("shots_on_target", SmallInteger, nullable=True),
    Column("corners", SmallInteger, nullable=True),
    Column("fouls", SmallInteger, nullable=True),
    Column("yellow_cards", SmallInteger, nullable=True),
    Column("red_cards", SmallInteger, nullable=True),
    Column("xg", Float, nullable=True, comment="Team expected goals, when the source has it"),
    UniqueConstraint("match_id", "side"),
    CheckConstraint("side IN ('home', 'away')", name="side_valid"),
    CheckConstraint(
        "shots >= 0 AND shots_on_target >= 0 AND corners >= 0 AND fouls >= 0"
        " AND yellow_cards >= 0 AND red_cards >= 0 AND xg >= 0",
        name="stats_non_negative",
    ),
    CheckConstraint("shots_on_target <= shots", name="on_target_not_above_shots"),
)

match_odds = Table(
    "match_odds",
    metadata,
    Column(
        "match_id",
        String,
        ForeignKey("matches.match_id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column("bookmaker", String, primary_key=True, comment="e.g. 'pinnacle', 'market_avg'"),
    Column("market", String, primary_key=True, comment="'1x2' or 'ou_2.5'"),
    Column("outcome", String, primary_key=True, comment="home/draw/away or over/under"),
    Column("price", Float, nullable=False, comment="Closing decimal odds"),
    CheckConstraint("price > 1", name="price_above_one"),
    CheckConstraint(
        "(market = '1x2' AND outcome IN ('home', 'draw', 'away'))"
        " OR (market = 'ou_2.5' AND outcome IN ('over', 'under'))",
        name="outcome_matches_market",
    ),
)

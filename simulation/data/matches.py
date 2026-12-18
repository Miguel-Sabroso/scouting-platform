"""Queries the simulator needs: played matches, league size and closing odds.

Every function returns a Polars DataFrame with a fixed schema, also when the
query finds nothing, so callers never have to special-case empty results.
"""

from collections.abc import Sequence

import polars as pl
from sqlalchemy import Connection, text

from core.domain import Competition, Season

PLAYED_SCHEMA = {
    "match_id": pl.String,
    "season": pl.Int32,
    "match_date": pl.Date,
    "home_team_id": pl.String,
    "away_team_id": pl.String,
    "home_goals": pl.Int32,
    "away_goals": pl.Int32,
}

ODDS_SCHEMA = {
    "match_id": pl.String,
    "prob_home": pl.Float64,
    "prob_draw": pl.Float64,
    "prob_away": pl.Float64,
}


class MissingDataError(Exception):
    """The database lacks something the simulator needs."""


def played_matches(
    conn: Connection, competition: Competition, seasons: Sequence[Season]
) -> pl.DataFrame:
    """Played matches of the given seasons, in chronological order."""
    rows = conn.execute(
        text(
            """
            SELECT match_id, season, match_date, home_team_id, away_team_id,
                   home_goals, away_goals
            FROM matches
            WHERE competition_id = :competition
              AND season = ANY(:seasons)
              AND status = 'played'
            ORDER BY match_date, match_id
            """
        ),
        {"competition": competition.value, "seasons": [s.start_year for s in seasons]},
    ).all()
    return pl.DataFrame([tuple(r) for r in rows], schema=PLAYED_SCHEMA, orient="row")


def league_size(conn: Connection, competition: Competition) -> int:
    size = conn.execute(
        text("SELECT teams_per_season FROM competitions WHERE competition_id = :c"),
        {"c": competition.value},
    ).scalar_one_or_none()
    if size is None:
        raise MissingDataError(
            f"No league size for {competition.value}: run the data_platform `load` command"
        )
    return int(size)


def closing_probabilities(
    conn: Connection, competition: Competition, seasons: Sequence[Season], bookmaker: str
) -> pl.DataFrame:
    """Margin-free 1X2 probabilities implied by one bookmaker's closing odds."""
    rows = conn.execute(
        text(
            """
            SELECT o.match_id, o.prob_home, o.prob_draw, o.prob_away
            FROM match_odds_1x2_valid o
            JOIN matches m ON m.match_id = o.match_id
            WHERE m.competition_id = :competition
              AND m.season = ANY(:seasons)
              AND o.bookmaker = :bookmaker
            ORDER BY o.match_id
            """
        ),
        {
            "competition": competition.value,
            "seasons": [s.start_year for s in seasons],
            "bookmaker": bookmaker,
        },
    ).all()
    return pl.DataFrame([tuple(r) for r in rows], schema=ODDS_SCHEMA, orient="row")

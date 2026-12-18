"""The database itself rejects impossible data, whatever code tries to load it."""

from datetime import date
from typing import Any

import pytest
from sqlalchemy import Connection, insert
from sqlalchemy.exc import IntegrityError

from data_platform.db.schema import competitions, match_odds, match_team_stats, matches, teams

pytestmark = pytest.mark.db

MATCH_ID = "ES1-2025-real-madrid-getafe"


def seed(conn: Connection) -> None:
    conn.execute(
        insert(competitions).values(
            competition_id="ES1", name="LaLiga", country="ES", tier=1, data_level="intermediate"
        )
    )
    conn.execute(
        insert(teams),
        [
            {"team_id": "real-madrid", "name": "Real Madrid"},
            {"team_id": "getafe", "name": "Getafe CF"},
        ],
    )


def a_match(**overrides: Any) -> dict[str, Any]:
    row: dict[str, Any] = {
        "match_id": MATCH_ID,
        "competition_id": "ES1",
        "season": 2025,
        "match_date": date(2025, 9, 20),
        "home_team_id": "real-madrid",
        "away_team_id": "getafe",
        "status": "played",
        "home_goals": 2,
        "away_goals": 0,
        "home_goals_ht": 1,
        "away_goals_ht": 0,
        "source": "test",
    }
    return row | overrides


def test_valid_match_with_stats_and_odds_is_accepted(conn: Connection) -> None:
    seed(conn)
    conn.execute(insert(matches).values(a_match()))
    conn.execute(
        insert(match_team_stats).values(
            match_id=MATCH_ID, team_id="real-madrid", side="home", shots=15, shots_on_target=6
        )
    )
    conn.execute(
        insert(match_odds).values(
            match_id=MATCH_ID, bookmaker="pinnacle", market="1x2", outcome="home", price=1.35
        )
    )


def test_scheduled_match_without_goals_is_accepted(conn: Connection) -> None:
    seed(conn)
    conn.execute(
        insert(matches).values(
            a_match(
                status="scheduled",
                home_goals=None,
                away_goals=None,
                home_goals_ht=None,
                away_goals_ht=None,
            )
        )
    )


@pytest.mark.parametrize(
    ("overrides", "constraint"),
    [
        ({"away_team_id": "real-madrid"}, "distinct_teams"),
        ({"home_goals": None}, "goals_match_status"),
        ({"status": "scheduled"}, "goals_match_status"),  # scheduled but with a score
        # Breaks status_valid and goals_match_status; Postgres reports whichever it checks first.
        ({"status": "postponed"}, "status_valid|goals_match_status"),
        ({"home_goals": -1}, "goals_non_negative"),
        ({"home_goals_ht": 3}, "half_time_not_above_full_time"),
        ({"season": 25}, "season_range"),
    ],
)
def test_impossible_matches_are_rejected(
    conn: Connection, overrides: dict[str, Any], constraint: str
) -> None:
    seed(conn)

    with pytest.raises(IntegrityError, match=constraint):
        conn.execute(insert(matches).values(a_match(**overrides)))


@pytest.mark.parametrize(
    ("row", "constraint"),
    [
        ({"market": "1x2", "outcome": "home", "price": 0.9}, "price_above_one"),
        ({"market": "1x2", "outcome": "over", "price": 1.9}, "outcome_matches_market"),
    ],
)
def test_impossible_odds_are_rejected(
    conn: Connection, row: dict[str, Any], constraint: str
) -> None:
    seed(conn)
    conn.execute(insert(matches).values(a_match()))

    with pytest.raises(IntegrityError, match=constraint):
        conn.execute(insert(match_odds).values(match_id=MATCH_ID, bookmaker="pinnacle", **row))


def test_shots_on_target_cannot_exceed_shots(conn: Connection) -> None:
    seed(conn)
    conn.execute(insert(matches).values(a_match()))

    with pytest.raises(IntegrityError, match="on_target_not_above_shots"):
        conn.execute(
            insert(match_team_stats).values(
                match_id=MATCH_ID, team_id="getafe", side="away", shots=3, shots_on_target=5
            )
        )


def test_team_ids_must_be_slugs(conn: Connection) -> None:
    with pytest.raises(IntegrityError, match="team_id_slug"):
        conn.execute(insert(teams).values(team_id="Real Madrid", name="Real Madrid"))

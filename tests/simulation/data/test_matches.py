"""The simulator's queries, against a real PostgreSQL.

Data is inserted with plain SQL, not with data_platform's loader: the simulator
only depends on the database contract, and so do its tests.
"""

from datetime import date

import pytest
from sqlalchemy import Connection, text

from core.domain import Competition, Season
from simulation.data.matches import (
    MissingDataError,
    closing_probabilities,
    league_size,
    played_matches,
)

pytestmark = pytest.mark.db


def seed(conn: Connection, teams_per_season: int | None = 20) -> None:
    conn.execute(
        text("INSERT INTO competitions VALUES ('ES1', 'LaLiga', 'ES', 1, 'intermediate', :n)"),
        {"n": teams_per_season},
    )
    conn.execute(text("INSERT INTO teams (team_id, name) VALUES ('a', 'A'), ('b', 'B')"))
    conn.execute(
        text(
            """
            INSERT INTO matches (match_id, competition_id, season, match_date, home_team_id,
                                 away_team_id, status, home_goals, away_goals, source)
            VALUES
              ('ES1-2025-b-a', 'ES1', 2025, '2026-02-01', 'b', 'a', 'played', 0, 0, 'test'),
              ('ES1-2025-a-b', 'ES1', 2025, '2025-09-01', 'a', 'b', 'played', 2, 1, 'test'),
              ('ES1-2024-a-b', 'ES1', 2024, '2024-09-01', 'a', 'b', 'played', 1, 1, 'test')
            """
        )
    )
    conn.execute(
        text(
            """
            INSERT INTO match_odds VALUES
              ('ES1-2025-a-b', 'pinnacle', '1x2', 'home', 2.0),
              ('ES1-2025-a-b', 'pinnacle', '1x2', 'draw', 3.5),
              ('ES1-2025-a-b', 'pinnacle', '1x2', 'away', 4.0)
            """
        )
    )


def test_played_matches_of_one_season_in_date_order(conn: Connection) -> None:
    seed(conn)

    df = played_matches(conn, Competition.LALIGA, [Season(2025)])

    assert df["match_id"].to_list() == ["ES1-2025-a-b", "ES1-2025-b-a"]
    assert df.row(0, named=True)["match_date"] == date(2025, 9, 1)
    assert (df["home_goals"][0], df["away_goals"][0]) == (2, 1)


def test_empty_result_keeps_the_schema(conn: Connection) -> None:
    seed(conn)

    df = played_matches(conn, Competition.SEGUNDA, [Season(2025)])

    assert df.height == 0
    assert "home_goals" in df.columns


def test_league_size(conn: Connection) -> None:
    seed(conn)

    assert league_size(conn, Competition.LALIGA) == 20


def test_missing_league_size_is_explained(conn: Connection) -> None:
    seed(conn, teams_per_season=None)

    with pytest.raises(MissingDataError, match="load"):
        league_size(conn, Competition.LALIGA)


def test_closing_probabilities_have_no_margin(conn: Connection) -> None:
    seed(conn)

    df = closing_probabilities(conn, Competition.LALIGA, [Season(2025)], "pinnacle")

    row = df.row(0, named=True)
    assert row["match_id"] == "ES1-2025-a-b"
    assert row["prob_home"] + row["prob_draw"] + row["prob_away"] == pytest.approx(1.0)
    # 1/2.0 = 0.5 of a 1.0357 overround
    assert row["prob_home"] == pytest.approx(0.5 / (1 / 2.0 + 1 / 3.5 + 1 / 4.0))

"""Turning clean tables into database rows (no database needed)."""

import pytest

from core.domain import Competition, Season
from data_platform.clean.football_data import CleanTables, clean_season
from data_platform.db.load import (
    match_id,
    match_rows,
    odds_rows,
    read_competitions,
    team_stat_rows,
)
from data_platform.entities.teams import TeamRegistry, UnknownTeamError

CSV = (
    "Div,Date,HomeTeam,AwayTeam,FTHG,FTAG,FTR,HS,AS,HST,AST,PSCH,PSCD,PSCA\n"
    "SP1,15/08/2025,Alaves,Getafe,3,0,H,14,6,7,2,2.1,3.3,3.8\n"
)


def tables(csv: str = CSV) -> CleanTables:
    return clean_season(csv.encode(), Competition.LALIGA, Season(2025))


def test_match_rows_use_canonical_ids() -> None:
    [row] = match_rows(tables().matches, TeamRegistry.from_csv())

    assert row["match_id"] == "ES1-2025-alaves-getafe"
    assert row["match_id"] == match_id("ES1", 2025, "alaves", "getafe")
    assert (row["home_team_id"], row["away_team_id"]) == ("alaves", "getafe")
    assert (row["competition_id"], row["status"], row["source"]) == (
        "ES1",
        "played",
        "football_data",
    )
    assert (row["home_goals"], row["away_goals"]) == (3, 0)


def test_team_stat_rows_pick_the_right_team_for_each_side() -> None:
    rows = team_stat_rows(tables().team_stats, TeamRegistry.from_csv())

    by_side = {r["side"]: r for r in rows}
    assert by_side["home"]["team_id"] == "alaves"
    assert by_side["away"]["team_id"] == "getafe"
    assert by_side["away"]["shots"] == 6


def test_odds_rows() -> None:
    rows = odds_rows(tables().odds, TeamRegistry.from_csv())

    assert {(r["bookmaker"], r["outcome"], r["price"]) for r in rows} == {
        ("pinnacle", "home", 2.1),
        ("pinnacle", "draw", 3.3),
        ("pinnacle", "away", 3.8),
    }


def test_unknown_team_stops_the_load() -> None:
    with pytest.raises(UnknownTeamError):
        match_rows(tables(CSV.replace("Getafe", "Atlantis FC")).matches, TeamRegistry.from_csv())


def test_reference_competitions_match_the_canonical_codes() -> None:
    comps = {c.competition_id: c for c in read_competitions()}

    assert set(comps) == {c.value for c in Competition}
    assert comps["ES1"].teams_per_season == 20
    assert comps["ES2"].teams_per_season == 22

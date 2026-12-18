from datetime import date, time

import polars as pl
import pytest

from core.domain import Competition, Season
from data_platform.clean.football_data import CleaningError, CleanTables, clean_season

BOM = "﻿"

# Modern season: dd/mm/yyyy, kick-off time, shots, xG and both closing bookmakers.
MODERN = (
    BOM + "Div,Date,Time,HomeTeam,AwayTeam,FTHG,FTAG,FTR,HTHG,HTAG,HS,AS,HST,AST,HC,AC,"
    "HF,AF,HY,AY,HR,AR,HxG,AxG,PSCH,PSCD,PSCA,AvgCH,AvgCD,AvgCA,AvgC>2.5,AvgC<2.5\n"
    "SP1,15/08/2026,19:00,Alaves,Getafe,3,0,H,1,0,14,6,7,2,5,3,"
    "12,15,1,3,0,0,1.93,0.24,2.10,3.30,3.80,2.05,3.25,3.70,2.20,1.70\n"
    "SP1,16/08/2026,21:30,Sevilla,Vallecano,1,1,D,0,1,10,9,4,3,6,4,"
    "11,10,2,2,0,1,1.10,0.95,,,,2.30,3.10,3.20,1.95,1.85\n"
)

# Old Segunda season: dd/mm/yy, no time, no shots, no xG, Pinnacle 1X2 only,
# plus the blank trailing rows found in 2012/13.
OLD = (
    BOM + "Div,Date,HomeTeam,AwayTeam,FTHG,FTAG,FTR,HTHG,HTAG,PSCH,PSCD,PSCA\n"
    "SP2,18/08/12,Xerez,Barcelona B,2,1,H,1,1,2.5,3.2,2.9\n"
    ",,,,,,,,,,,\n"
    ",,,,,,,,,,,\n"
)


def clean(csv: str, competition: Competition = Competition.LALIGA, year: int = 2026) -> CleanTables:
    return clean_season(csv.encode("utf-8"), competition, Season(year))


def clean_old() -> CleanTables:
    return clean(OLD, Competition.SEGUNDA, 2012)


def test_modern_season_matches() -> None:
    tables = clean(MODERN)

    m = tables.matches.row(0, named=True)
    assert m["competition"] == "ES1"
    assert m["season"] == 2026
    assert m["match_date"] == date(2026, 8, 15)
    assert m["kickoff_time"] == time(19, 0)
    assert (m["home_team"], m["away_team"]) == ("Alaves", "Getafe")
    assert (m["home_goals"], m["away_goals"], m["home_goals_ht"]) == (3, 0, 1)
    assert tables.dropped_blank_rows == 0


def test_team_stats_has_one_row_per_team_and_match() -> None:
    stats = clean(MODERN).team_stats

    assert stats.height == 4
    away = stats.filter(pl.col("team") == "Getafe").row(0, named=True)
    assert away["side"] == "away"
    assert (away["shots"], away["shots_on_target"], away["xg"]) == (6, 2, 0.24)


def test_odds_are_long_and_skip_missing_prices() -> None:
    odds = clean(MODERN).odds

    # Match 1: 3 Pinnacle + 3 average 1X2 + 2 average over/under = 8.
    # Match 2: Pinnacle is empty, so 3 + 2 = 5.
    assert odds.height == 13
    pinnacle_home = odds.filter(
        (pl.col("home_team") == "Alaves")
        & (pl.col("bookmaker") == "pinnacle")
        & (pl.col("outcome") == "home")
    )
    assert pinnacle_home["price"].to_list() == [2.10]
    assert set(odds["market"].unique()) == {"1x2", "ou_2.5"}


def test_old_season_dates_blank_rows_and_missing_columns() -> None:
    tables = clean_old()

    assert tables.dropped_blank_rows == 2
    m = tables.matches.row(0, named=True)
    assert m["match_date"] == date(2012, 8, 18)  # "12" means 2012, not year 12
    assert m["kickoff_time"] is None
    stats = tables.team_stats
    assert stats["shots"].null_count() == 2
    assert stats["xg"].null_count() == 2
    assert tables.odds.height == 3  # Pinnacle 1X2 only


def test_zero_odds_mean_missing_and_are_counted() -> None:
    # Real case: Barcelona-Girona 2025/26 has Pinnacle over/under 2.5 = 0.
    csv = (
        "Div,Date,HomeTeam,AwayTeam,FTHG,FTAG,FTR,PSCH,PSCD,PSCA,PC>2.5,PC<2.5\n"
        "SP1,18/10/2025,Barcelona,Girona,2,1,H,1.2,7,12,0,0\n"
    )

    tables = clean(csv, year=2025)

    assert tables.dropped_odds == 2
    assert set(tables.odds["market"]) == {"1x2"}
    assert (tables.odds["price"] > 1).all()


def test_more_shots_on_target_than_shots_becomes_unknown() -> None:
    # Real case: Burgos at Huesca, 2024/25: 5 shots, 7 on target.
    csv = (
        "Div,Date,HomeTeam,AwayTeam,FTHG,FTAG,FTR,HS,AS,HST,AST,HC,AC\n"
        "SP2,07/09/2024,Huesca,Burgos,1,0,H,12,5,4,7,6,4\n"
    )

    tables = clean(csv, Competition.SEGUNDA, 2024)

    burgos = tables.team_stats.filter(pl.col("team") == "Burgos").row(0, named=True)
    huesca = tables.team_stats.filter(pl.col("team") == "Huesca").row(0, named=True)
    assert tables.nulled_shot_pairs == 1
    assert (burgos["shots"], burgos["shots_on_target"]) == (None, None)
    assert burgos["corners"] == 4  # the rest of the row is kept
    assert (huesca["shots"], huesca["shots_on_target"]) == (12, 4)


def test_every_season_has_the_same_schema() -> None:
    modern = clean(MODERN)
    old = clean_old()

    assert modern.matches.schema == old.matches.schema
    assert modern.team_stats.schema == old.team_stats.schema
    assert modern.odds.schema == old.odds.schema


def test_result_inconsistent_with_score_is_an_error() -> None:
    with pytest.raises(CleaningError, match="FTR does not match"):
        clean(OLD.replace(",2,1,H,", ",2,1,A,"), Competition.SEGUNDA, 2012)  # 2-1 as away win


def test_non_numeric_goals_are_an_error() -> None:
    broken = MODERN.replace(",3,0,H,", ",3.5,0,H,")

    with pytest.raises(pl.exceptions.InvalidOperationError):
        clean(broken)


def test_missing_required_column_is_an_error() -> None:
    with pytest.raises(CleaningError, match="FTR"):
        clean("Div,Date,HomeTeam,AwayTeam,FTHG,FTAG\nSP1,15/08/2026,A,B,1,0\n")


def test_unparseable_date_is_an_error() -> None:
    with pytest.raises(CleaningError, match="Unparseable dates"):
        clean(MODERN.replace("15/08/2026", "2026-08-15"))

"""Loading into a real PostgreSQL: upserts, idempotence, the odds view and quality checks."""

from pathlib import Path

import pytest
from sqlalchemy import Connection, text

from core.domain import Competition, Season
from data_platform.clean.football_data import clean_season
from data_platform.clean.store import CleanStore
from data_platform.db.load import (
    CompetitionInfo,
    load_football_data,
    load_reference,
    read_competitions,
)
from data_platform.db.quality import run_quality_checks
from data_platform.entities.teams import TeamRegistry

pytestmark = pytest.mark.db

SEASON = Season(2024)
# A tiny two-team "league": each team hosts the other once.
CSV = (
    "Div,Date,HomeTeam,AwayTeam,FTHG,FTAG,FTR,HS,AS,HST,AST,"
    "PSCH,PSCD,PSCA,AvgCH,AvgCD,AvgCA\n"
    "SP1,15/08/2024,Alaves,Getafe,3,0,H,14,6,7,2,2.10,3.30,3.80,2.05,3.25,3.70\n"
    # Average odds with a -27% margin: a source error the view must exclude.
    "SP1,20/01/2025,Getafe,Alaves,1,1,D,8,9,3,4,2.60,3.10,2.90,5.13,3.88,3.59\n"
)
TINY_LEAGUE = CompetitionInfo("ES1", "LaLiga", "ES", 1, "intermediate", teams_per_season=2)


def write_clean(root: Path, csv: str = CSV) -> CleanStore:
    store = CleanStore(root)
    t = clean_season(csv.encode(), Competition.LALIGA, SEASON)
    for name, df in (("matches", t.matches), ("team_stats", t.team_stats), ("odds", t.odds)):
        store.write("football_data", name, Competition.LALIGA, SEASON, df)
    return store


def load(conn: Connection, store: CleanStore) -> None:
    registry = TeamRegistry.from_csv()
    load_reference(conn, registry, read_competitions())
    outcomes = load_football_data(conn, store, registry, [Competition.LALIGA], [SEASON])
    assert [o.status for o in outcomes] == ["loaded"]


def counts(conn: Connection) -> dict[str, int]:
    tables = ["competitions", "teams", "team_aliases", "matches", "match_team_stats", "match_odds"]
    return {t: conn.execute(text(f"SELECT COUNT(*) FROM {t}")).scalar_one() for t in tables}


def test_load_writes_every_table(conn: Connection, tmp_path: Path) -> None:
    load(conn, write_clean(tmp_path))

    c = counts(conn)
    assert c["teams"] == 74
    assert c["matches"] == 2
    assert c["match_team_stats"] == 4
    assert c["match_odds"] == 12  # 2 matches x 2 bookmakers x 3 outcomes


def test_loading_twice_changes_nothing(conn: Connection, tmp_path: Path) -> None:
    store = write_clean(tmp_path)
    load(conn, store)
    first = counts(conn)

    load(conn, store)

    assert counts(conn) == first


def test_corrected_source_data_overwrites_the_row(conn: Connection, tmp_path: Path) -> None:
    load(conn, write_clean(tmp_path))

    corrected = CSV.replace("Alaves,Getafe,3,0,H", "Alaves,Getafe,2,0,H")
    load(conn, write_clean(tmp_path, corrected))

    goals = conn.execute(
        text("SELECT home_goals FROM matches WHERE match_id = 'ES1-2024-alaves-getafe'")
    ).scalar_one()
    assert goals == 2


def test_view_excludes_impossible_margins_and_removes_the_margin(
    conn: Connection, tmp_path: Path
) -> None:
    load(conn, write_clean(tmp_path))

    rows = conn.execute(
        text(
            "SELECT match_id, bookmaker, overround, prob_home + prob_draw + prob_away AS total "
            "FROM match_odds_1x2_valid ORDER BY match_id, bookmaker"
        )
    ).all()

    # 4 sets loaded, 1 excluded (Getafe-Alaves market average, overround ~0.73).
    assert [(r.match_id, r.bookmaker) for r in rows] == [
        ("ES1-2024-alaves-getafe", "market_avg"),
        ("ES1-2024-alaves-getafe", "pinnacle"),
        ("ES1-2024-getafe-alaves", "pinnacle"),
    ]
    assert all(1.0 <= r.overround <= 1.15 for r in rows)
    assert all(r.total == pytest.approx(1.0) for r in rows)


def test_quality_checks_pass_on_a_complete_season(conn: Connection, tmp_path: Path) -> None:
    load(conn, write_clean(tmp_path))

    results = run_quality_checks(conn, [TINY_LEAGUE], current=Season(2026))

    failed = [r for r in results if not r.passed]
    assert failed == []
    info = next(r for r in results if not r.blocking)
    assert info.detail.startswith("1 of 4")


def test_quality_checks_catch_an_incomplete_season(conn: Connection, tmp_path: Path) -> None:
    only_first_match = "\n".join(CSV.splitlines()[:2]) + "\n"
    load(conn, write_clean(tmp_path, only_first_match))

    results = run_quality_checks(conn, [TINY_LEAGUE], current=Season(2026))

    shape = next(r for r in results if r.name == "ES1 season shape")
    assert not shape.passed
    assert "1 matches, expected 2" in shape.detail


def test_season_in_progress_may_be_incomplete(conn: Connection, tmp_path: Path) -> None:
    only_first_match = "\n".join(CSV.splitlines()[:2]) + "\n"
    load(conn, write_clean(tmp_path, only_first_match))

    results = run_quality_checks(conn, [TINY_LEAGUE], current=SEASON)

    assert next(r for r in results if r.name == "ES1 season shape").passed

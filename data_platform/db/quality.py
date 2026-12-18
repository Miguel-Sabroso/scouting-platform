"""Data quality checks run after every load.

The CHECK constraints guarantee each *row* is possible; these checks look at the
data *as a whole*: is every season complete, does every team play the right
number of matches, are odds sets complete? A failed check does not undo the
load, but the `load` command exits with an error so nobody uses broken data
without noticing.

Expected numbers come from data_platform/reference/competitions.csv: in a
double round-robin league with n teams there are n * (n - 1) matches and every
team plays 2 * (n - 1) of them (LaLiga: 20 teams, 380 matches, 38 per team).
"""

from collections.abc import Iterable
from dataclasses import dataclass

from sqlalchemy import Connection, text

from core.domain import Season
from data_platform.db.load import CompetitionInfo


@dataclass(frozen=True)
class CheckResult:
    name: str
    passed: bool
    detail: str
    blocking: bool = True  # False: informative only, never fails the load


def run_quality_checks(
    conn: Connection, comps: Iterable[CompetitionInfo], current: Season
) -> list[CheckResult]:
    results: list[CheckResult] = []
    for comp in comps:
        results += _season_shape(conn, comp, current)
    results.append(_team_stats_complete(conn))
    results.append(_odds_sets_complete(conn))
    results.append(_invalid_odds(conn))
    return results


def _season_shape(conn: Connection, comp: CompetitionInfo, current: Season) -> list[CheckResult]:
    n = comp.teams_per_season
    expected_matches, expected_per_team = n * (n - 1), 2 * (n - 1)
    rows = conn.execute(
        text(
            """
            WITH appearances AS (
                SELECT season, home_team_id AS team_id FROM matches WHERE competition_id = :c
                UNION ALL
                SELECT season, away_team_id FROM matches WHERE competition_id = :c
            ),
            per_team AS (
                SELECT season, team_id, COUNT(*) AS played FROM appearances GROUP BY 1, 2
            )
            SELECT season,
                   COUNT(*) AS teams,
                   SUM(played) / 2 AS matches,
                   MIN(played) AS min_played,
                   MAX(played) AS max_played
            FROM per_team GROUP BY season ORDER BY season
            """
        ),
        {"c": comp.competition_id},
    ).all()

    problems: list[str] = []
    for season, n_teams, n_matches, min_played, max_played in rows:
        label = Season(season).label
        if season >= current.start_year:
            # Season in progress: it can only be incomplete, never too big.
            if n_teams > n or n_matches > expected_matches or max_played > expected_per_team:
                problems.append(f"{label}: too much data ({n_teams} teams, {n_matches} matches)")
            continue
        if n_teams != n:
            problems.append(f"{label}: {n_teams} teams, expected {n}")
        if n_matches != expected_matches:
            problems.append(f"{label}: {n_matches} matches, expected {expected_matches}")
        if min_played != expected_per_team or max_played != expected_per_team:
            problems.append(
                f"{label}: teams play {min_played}-{max_played} matches, "
                f"expected {expected_per_team}"
            )
    detail = "; ".join(problems) or f"{len(rows)} seasons with the expected shape"
    return [CheckResult(f"{comp.competition_id} season shape", not problems, detail)]


def _team_stats_complete(conn: Connection) -> CheckResult:
    bad = conn.execute(
        text(
            """
            SELECT COUNT(*) FROM matches m
            WHERE m.status = 'played'
              AND (SELECT COUNT(*) FROM match_team_stats s WHERE s.match_id = m.match_id) <> 2
            """
        )
    ).scalar_one()
    return CheckResult(
        "team stats: two rows per played match",
        bad == 0,
        f"{bad} matches without exactly 2 team rows" if bad else "ok",
    )


def _odds_sets_complete(conn: Connection) -> CheckResult:
    bad = conn.execute(
        text(
            """
            SELECT COUNT(*) FROM (
                SELECT match_id, bookmaker FROM match_odds WHERE market = '1x2'
                GROUP BY match_id, bookmaker HAVING COUNT(*) <> 3
            ) incomplete
            """
        )
    ).scalar_one()
    return CheckResult(
        "1X2 odds: home, draw and away together",
        bad == 0,
        f"{bad} incomplete 1X2 sets" if bad else "ok",
    )


def _invalid_odds(conn: Connection) -> CheckResult:
    total, valid = conn.execute(
        text(
            """
            SELECT
                (SELECT COUNT(DISTINCT (match_id, bookmaker)) FROM match_odds WHERE market = '1x2'),
                (SELECT COUNT(*) FROM match_odds_1x2_valid)
            """
        )
    ).one()
    excluded = total - valid
    return CheckResult(
        "1X2 odds with an impossible margin (excluded from match_odds_1x2_valid)",
        True,
        f"{excluded} of {total} match-bookmaker sets excluded",
        blocking=False,
    )

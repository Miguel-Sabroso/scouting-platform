"""Remaining fixtures of a league season, worked out from the played matches.

A league is a double round-robin: with n teams, every team hosts each of the
other n - 1 once, so the whole season is every ordered pair (home, away) of
distinct teams: n * (n - 1) matches (LaLiga: 20 * 19 = 380). The matches still
to play are simply that full set minus the ones already played.

What this does NOT give is the date of each remaining match. For a model whose
team ratings stay fixed during the simulation the order does not change the
final table, so the simulator does not need it (docs/PLAN.md, phase 2, step 0).
"""

import polars as pl

FIXTURE_SCHEMA = {"home_team_id": pl.String, "away_team_id": pl.String}


class FixtureError(Exception):
    """The played matches are not consistent with a double round-robin."""


def remaining_fixtures(played: pl.DataFrame, n_teams: int) -> pl.DataFrame:
    """Matches still to play in one season. `played` holds that season's matches."""
    pairs = list(zip(played["home_team_id"], played["away_team_id"], strict=True))
    teams = sorted({team for pair in pairs for team in pair})

    if len(teams) != n_teams:
        raise FixtureError(
            f"{len(teams)} teams have played so far, expected {n_teams}: the full list of "
            "teams is not known yet (too early in the season?)"
        )
    seen: set[tuple[str, str]] = set()
    for pair in pairs:
        if pair in seen:
            raise FixtureError(f"{pair[0]} hosted {pair[1]} twice in the same season")
        seen.add(pair)

    # With every team known and no pair repeated, each team ends with exactly
    # 2 * (n - 1) matches by construction (tested in tests/simulation/test_fixtures.py).
    remaining = [
        (home, away)
        for home in teams
        for away in teams
        if home != away and (home, away) not in seen
    ]
    return pl.DataFrame(remaining, schema=FIXTURE_SCHEMA, orient="row")

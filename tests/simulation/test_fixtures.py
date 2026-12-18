import itertools

import polars as pl
import pytest

from simulation.fixtures import FixtureError, remaining_fixtures

TEAMS = ["a", "b", "c", "d"]  # 4-team league: 12 matches, 6 per team


def played(*pairs: tuple[str, str]) -> pl.DataFrame:
    return pl.DataFrame(
        list(pairs), schema={"home_team_id": pl.String, "away_team_id": pl.String}, orient="row"
    )


def first_round() -> pl.DataFrame:
    # Every team has played at least once, so all 4 are known.
    return played(("a", "b"), ("c", "d"), ("b", "c"), ("d", "a"))


def test_remaining_is_every_pair_not_yet_played() -> None:
    remaining = remaining_fixtures(first_round(), n_teams=4)

    pairs = set(zip(remaining["home_team_id"], remaining["away_team_id"], strict=True))
    assert len(pairs) == 12 - 4
    assert ("a", "b") not in pairs  # already played
    assert ("b", "a") in pairs  # the return leg is still to play
    assert all(home != away for home, away in pairs)


def test_every_team_completes_its_season() -> None:
    done = first_round()
    remaining = remaining_fixtures(done, n_teams=4)

    appearances = [
        team
        for df in (done, remaining)
        for pair in zip(df["home_team_id"], df["away_team_id"], strict=True)
        for team in pair
    ]
    for team in TEAMS:
        assert appearances.count(team) == 2 * (4 - 1)


def test_finished_season_has_nothing_left() -> None:
    everything = played(*itertools.permutations(TEAMS, 2))

    assert remaining_fixtures(everything, n_teams=4).height == 0


def test_too_early_in_the_season_is_an_error() -> None:
    with pytest.raises(FixtureError, match="3 teams have played so far, expected 4"):
        remaining_fixtures(played(("a", "b"), ("b", "c")), n_teams=4)


def test_a_repeated_match_is_an_error() -> None:
    with pytest.raises(FixtureError, match="a hosted b twice"):
        remaining_fixtures(played(("a", "b"), ("c", "d"), ("a", "b")), n_teams=4)

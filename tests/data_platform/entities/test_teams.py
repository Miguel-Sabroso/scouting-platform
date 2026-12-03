import polars as pl
import pytest

from data_platform.entities.teams import (
    ReferenceDataError,
    Team,
    TeamRegistry,
    UnknownTeamError,
)

SOURCE = "football_data"


def small_registry() -> TeamRegistry:
    teams = [
        Team("real-madrid", "Real Madrid", None),
        Team("real-madrid-b", "Real Madrid Castilla", "real-madrid"),
        Team("getafe", "Getafe CF", None),
    ]
    aliases = {
        (SOURCE, "Real Madrid"): "real-madrid",
        (SOURCE, "Real Madrid B"): "real-madrid-b",
        (SOURCE, "Getafe"): "getafe",
    }
    return TeamRegistry(teams, aliases)


# --- The real reference files shipped with the repo --------------------------


def test_reference_files_are_consistent() -> None:
    registry = TeamRegistry.from_csv()  # raises if anything contradicts itself

    used = set(registry.aliases(SOURCE).values())
    unused = [t.team_id for t in registry.teams if t.team_id not in used]
    assert unused == [], "every team should be reachable from some alias"


def test_reference_encodes_the_tricky_cases() -> None:
    aliases = TeamRegistry.from_csv().aliases(SOURCE)

    # Same club, two spellings across seasons.
    assert aliases["Leonesa"] == aliases["Cultural Leonesa"] == "cultural-leonesa"
    # Two different clubs from the same city.
    assert aliases["Murcia"] != aliases["UCAM Murcia"]


# --- Resolution --------------------------------------------------------------


def test_resolve_adds_id_columns() -> None:
    df = pl.DataFrame(
        {"home_team": ["Real Madrid", "Getafe"], "away_team": ["Getafe", "Real Madrid B"]}
    )

    out = small_registry().resolve(
        df, SOURCE, {"home_team": "home_team_id", "away_team": "away_team_id"}
    )

    assert out["home_team_id"].to_list() == ["real-madrid", "getafe"]
    assert out["away_team_id"].to_list() == ["getafe", "real-madrid-b"]
    assert out["home_team"].to_list() == ["Real Madrid", "Getafe"]  # names are kept


def test_unknown_names_fail_with_suggestions() -> None:
    df = pl.DataFrame({"home_team": ["Real Madird", "Getafe", "Atlantis FC"]})

    with pytest.raises(UnknownTeamError) as err:
        small_registry().resolve(df, SOURCE, {"home_team": "home_team_id"})

    message = str(err.value)
    assert "'Real Madird' (similar: Real Madrid" in message
    assert "'Atlantis FC'" in message
    assert "'Getafe'" not in message


def test_aliases_are_per_source() -> None:
    df = pl.DataFrame({"home_team": ["Real Madrid"]})

    with pytest.raises(UnknownTeamError):
        small_registry().resolve(df, "another_source", {"home_team": "home_team_id"})


# --- Validation of the reference data ----------------------------------------


@pytest.mark.parametrize(
    ("teams", "aliases", "error"),
    [
        ([Team("a", "A", None), Team("a", "A2", None)], {}, "Duplicate team_id"),
        ([Team("Real Madrid", "Real Madrid", None)], {}, "Invalid team_id"),
        ([Team("a-b", "A B", "a")], {}, "unknown parent"),
        (
            [Team("a", "A", None), Team("a-b", "A B", "a"), Team("a-c", "A C", "a-b")],
            {},
            "is itself a reserve",
        ),
        ([Team("a", "A", None)], {(SOURCE, "A"): "zzz"}, "points to unknown"),
    ],
)
def test_inconsistent_reference_data_is_rejected(
    teams: list[Team], aliases: dict[tuple[str, str], str], error: str
) -> None:
    with pytest.raises(ReferenceDataError, match=error):
        TeamRegistry(teams, aliases)

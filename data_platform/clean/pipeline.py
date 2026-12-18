"""Run the cleaning step: latest raw version of each season -> clean Parquet."""

from collections.abc import Iterable
from dataclasses import dataclass

from core.domain import Competition, Season
from data_platform.clean.football_data import CleaningError, clean_season
from data_platform.clean.store import CleanStore
from data_platform.raw.store import RawStore

SOURCE = "football_data"


@dataclass(frozen=True)
class CleanOutcome:
    competition: Competition
    season: Season
    status: str  # "cleaned", "missing_raw" or "failed"
    detail: str


def clean_football_data(
    raw_store: RawStore,
    clean_store: CleanStore,
    competitions: Iterable[Competition],
    seasons: Iterable[Season],
) -> list[CleanOutcome]:
    outcomes: list[CleanOutcome] = []
    season_list = list(seasons)
    for competition in competitions:
        for season in season_list:
            outcomes.append(_clean_one(raw_store, clean_store, competition, season))
    return outcomes


def _clean_one(
    raw_store: RawStore, clean_store: CleanStore, competition: Competition, season: Season
) -> CleanOutcome:
    raw_path = raw_store.latest(SOURCE, competition, season)
    if raw_path is None:
        return CleanOutcome(competition, season, "missing_raw", "run fetch-raw first")
    try:
        tables = clean_season(raw_path.read_bytes(), competition, season)
    except CleaningError as exc:
        return CleanOutcome(competition, season, "failed", f"{raw_path.name}: {exc}")

    for table, df in (
        ("matches", tables.matches),
        ("team_stats", tables.team_stats),
        ("odds", tables.odds),
    ):
        clean_store.write(SOURCE, table, competition, season, df)
    detail = (
        f"{tables.matches.height} matches, {tables.odds.height} odds rows, "
        f"dropped: {tables.dropped_blank_rows} blank rows, {tables.dropped_odds} zero odds; "
        f"{tables.nulled_shot_pairs} impossible shot pairs set to unknown"
    )
    return CleanOutcome(competition, season, "cleaned", detail)

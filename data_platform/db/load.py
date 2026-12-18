"""Load reference data and clean football-data tables into PostgreSQL.

Every write is an upsert (INSERT ... ON CONFLICT DO UPDATE): running the load
twice leaves the database exactly as running it once. Functions receive an open
connection; the caller owns the transaction, so a failed load rolls back whole.
"""

import csv
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import polars as pl
from sqlalchemy import Connection, Table
from sqlalchemy.dialects.postgresql import insert

from core.domain import Competition, Season
from data_platform.clean.store import CleanStore
from data_platform.db.schema import (
    competitions,
    match_odds,
    match_team_stats,
    matches,
    team_aliases,
    teams,
)
from data_platform.entities.teams import REFERENCE_DIR, TeamRegistry

SOURCE = "football_data"


@dataclass(frozen=True)
class CompetitionInfo:
    competition_id: str
    name: str
    country: str
    tier: int
    data_level: str
    teams_per_season: int  # used by the quality checks, not stored in the database


def read_competitions(directory: Path = REFERENCE_DIR) -> list[CompetitionInfo]:
    with (directory / "competitions.csv").open(encoding="utf-8", newline="") as fh:
        return [
            CompetitionInfo(
                competition_id=r["competition_id"],
                name=r["name"],
                country=r["country"],
                tier=int(r["tier"]),
                data_level=r["data_level"],
                teams_per_season=int(r["teams_per_season"]),
            )
            for r in csv.DictReader(fh)
        ]


def upsert(conn: Connection, table: Table, rows: Sequence[Mapping[str, Any]]) -> int:
    """Insert rows; on primary-key conflict, overwrite every non-key column."""
    if not rows:
        return 0
    stmt = insert(table)
    key = [c.name for c in table.primary_key.columns]
    updates = {c.name: stmt.excluded[c.name] for c in table.columns if c.name not in key}
    if updates:
        stmt = stmt.on_conflict_do_update(index_elements=key, set_=updates)
    else:
        stmt = stmt.on_conflict_do_nothing(index_elements=key)
    conn.execute(stmt, list(rows))
    return len(rows)


def load_reference(
    conn: Connection, registry: TeamRegistry, comps: Iterable[CompetitionInfo]
) -> None:
    upsert(
        conn,
        competitions,
        [
            {
                "competition_id": c.competition_id,
                "name": c.name,
                "country": c.country,
                "tier": c.tier,
                "data_level": c.data_level,
            }
            for c in comps
        ],
    )
    # First teams before reserve sides, so every parent exists when its child arrives.
    ordered = sorted(registry.teams, key=lambda t: t.parent_team_id is not None)
    upsert(
        conn,
        teams,
        [
            {"team_id": t.team_id, "name": t.name, "parent_team_id": t.parent_team_id}
            for t in ordered
        ],
    )
    upsert(
        conn,
        team_aliases,
        [
            {"source": SOURCE, "alias": alias, "team_id": team_id}
            for alias, team_id in registry.aliases(SOURCE).items()
        ],
    )


def match_id(competition: str, season: int, home_team_id: str, away_team_id: str) -> str:
    """Deterministic match ID: the same match always gets the same ID."""
    return f"{competition}-{season}-{home_team_id}-{away_team_id}"


def _with_match_id(df: pl.DataFrame, registry: TeamRegistry) -> pl.DataFrame:
    resolved = registry.resolve(
        df, SOURCE, {"home_team": "home_team_id", "away_team": "away_team_id"}
    )
    return resolved.with_columns(
        pl.concat_str(
            [
                pl.col("competition"),
                pl.col("season").cast(pl.String),
                pl.col("home_team_id"),
                pl.col("away_team_id"),
            ],
            separator="-",
        ).alias("match_id")
    )


def match_rows(clean_matches: pl.DataFrame, registry: TeamRegistry) -> list[dict[str, Any]]:
    df = _with_match_id(clean_matches, registry)
    return df.select(
        "match_id",
        pl.col("competition").alias("competition_id"),
        "season",
        "match_date",
        "kickoff_time",
        "home_team_id",
        "away_team_id",
        pl.lit("played").alias("status"),
        "home_goals",
        "away_goals",
        "home_goals_ht",
        "away_goals_ht",
        pl.lit(SOURCE).alias("source"),
    ).to_dicts()


def team_stat_rows(clean_stats: pl.DataFrame, registry: TeamRegistry) -> list[dict[str, Any]]:
    df = _with_match_id(clean_stats, registry)
    team_id = (
        pl.when(pl.col("side") == "home")
        .then(pl.col("home_team_id"))
        .otherwise(pl.col("away_team_id"))
    )
    return df.select(
        "match_id",
        team_id.alias("team_id"),
        "side",
        "shots",
        "shots_on_target",
        "corners",
        "fouls",
        "yellow_cards",
        "red_cards",
        "xg",
    ).to_dicts()


def odds_rows(clean_odds: pl.DataFrame, registry: TeamRegistry) -> list[dict[str, Any]]:
    df = _with_match_id(clean_odds, registry)
    return df.select("match_id", "bookmaker", "market", "outcome", "price").to_dicts()


@dataclass(frozen=True)
class LoadOutcome:
    competition: Competition
    season: Season
    status: str  # "loaded" or "missing_clean"
    detail: str


def load_football_data(
    conn: Connection,
    clean_store: CleanStore,
    registry: TeamRegistry,
    comps: Iterable[Competition],
    seasons: Iterable[Season],
) -> list[LoadOutcome]:
    outcomes: list[LoadOutcome] = []
    season_list = list(seasons)
    for competition in comps:
        for season in season_list:
            paths = {
                table: clean_store.path(SOURCE, table, competition, season)
                for table in ("matches", "team_stats", "odds")
            }
            if not all(p.exists() for p in paths.values()):
                outcomes.append(
                    LoadOutcome(competition, season, "missing_clean", "run `clean` first")
                )
                continue
            n_matches = upsert(
                conn, matches, match_rows(pl.read_parquet(paths["matches"]), registry)
            )
            n_stats = upsert(
                conn,
                match_team_stats,
                team_stat_rows(pl.read_parquet(paths["team_stats"]), registry),
            )
            n_odds = upsert(conn, match_odds, odds_rows(pl.read_parquet(paths["odds"]), registry))
            detail = f"{n_matches} matches, {n_stats} team stats, {n_odds} odds"
            outcomes.append(LoadOutcome(competition, season, "loaded", detail))
    return outcomes

"""Command line entry point: `uv run python -m simulation <command>`.

Composition root: the only place that creates the database engine.
"""

import argparse
import sys
from collections.abc import Sequence
from datetime import date

import polars as pl
from sqlalchemy import create_engine

from core.domain import Competition, Season
from core.settings import get_settings
from simulation.data.matches import league_size, played_matches
from simulation.fixtures import remaining_fixtures


def _build_parser(current: Season) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m simulation")
    commands = parser.add_subparsers(dest="command", required=True)
    fixtures = commands.add_parser("fixtures", help="remaining matches of a season")
    fixtures.add_argument(
        "--competition", choices=[c.value for c in Competition], default=Competition.LALIGA.value
    )
    fixtures.add_argument("--season", type=int, default=current.start_year, help="start year")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    current = Season.containing(date.today())
    args = _build_parser(current).parse_args(argv)
    competition, season = Competition(args.competition), Season(args.season)

    engine = create_engine(get_settings().sqlalchemy_url)
    with engine.connect() as conn:
        played = played_matches(conn, competition, [season])
        n_teams = league_size(conn, competition)
    engine.dispose()

    remaining = remaining_fixtures(played, n_teams)
    per_team = _per_team(played, remaining)
    print(
        f"{competition.value} {season.label}: {played.height} played, {remaining.height} remaining"
    )
    with pl.Config(tbl_rows=n_teams, tbl_hide_dataframe_shape=True):
        print(per_team)
    return 0


def _per_team(played: pl.DataFrame, remaining: pl.DataFrame) -> pl.DataFrame:
    def appearances(df: pl.DataFrame, label: str) -> pl.DataFrame:
        return (
            pl.concat([df.select(team="home_team_id"), df.select(team="away_team_id")])
            .group_by("team")
            .agg(pl.len().alias(label))
        )

    return (
        appearances(played, "played")
        .join(appearances(remaining, "remaining"), on="team", how="full", coalesce=True)
        .fill_null(0)
        .sort("team")
    )


if __name__ == "__main__":
    sys.exit(main())

"""Command line entry point: `uv run python -m data_platform <command>`.

This is the composition root: the only place that builds concrete objects
(HTTP client, stores, sources) and wires them together.
"""

import argparse
import sys
from collections.abc import Sequence
from datetime import date

from core.domain import Competition, Season
from core.settings import get_settings
from data_platform.clean.pipeline import clean_football_data
from data_platform.clean.store import CleanStore
from data_platform.db.engine import create_db_engine
from data_platform.db.load import load_football_data, load_reference, read_competitions
from data_platform.db.quality import run_quality_checks
from data_platform.entities.teams import TeamRegistry
from data_platform.raw.ingest import ingest_raw
from data_platform.raw.store import RawStore
from data_platform.sources.football_data import FootballDataSource
from data_platform.sources.http import PoliteClient


def _add_scope_arguments(parser: argparse.ArgumentParser, current: Season) -> None:
    parser.add_argument(
        "--competitions",
        nargs="+",
        choices=[c.value for c in Competition],
        default=[c.value for c in Competition],
        help="canonical competition codes (default: all)",
    )
    parser.add_argument(
        "--from", dest="first", type=int, default=2012, help="first season start year"
    )
    parser.add_argument(
        "--to", dest="last", type=int, default=current.start_year, help="last season start year"
    )


def _build_parser(current: Season) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m data_platform")
    commands = parser.add_subparsers(dest="command", required=True)
    fetch = commands.add_parser("fetch-raw", help="download raw files from football-data.co.uk")
    _add_scope_arguments(fetch, current)
    clean = commands.add_parser("clean", help="raw football-data CSVs -> clean Parquet tables")
    _add_scope_arguments(clean, current)
    commands.add_parser(
        "check-teams", help="check every team name in the clean data has a canonical ID"
    )
    load = commands.add_parser(
        "load", help="load reference data and clean tables into PostgreSQL, then run checks"
    )
    _add_scope_arguments(load, current)
    return parser


def _load(
    clean_store: CleanStore, competitions: list[Competition], seasons: list[Season], current: Season
) -> int:
    registry = TeamRegistry.from_csv()
    comps = read_competitions()
    engine = create_db_engine(get_settings())
    # One transaction for the whole load: if anything fails, nothing is half-loaded.
    with engine.begin() as conn:
        load_reference(conn, registry, comps)
        outcomes = load_football_data(conn, clean_store, registry, competitions, seasons)
    with engine.connect() as conn:
        checks = run_quality_checks(conn, comps, current)
    engine.dispose()

    for o in outcomes:
        print(f"{o.competition.value} {o.season.label:8} {o.status:13} {o.detail}")
    print("\nQuality checks:")
    for c in checks:
        mark = "OK  " if c.passed else ("FAIL" if c.blocking else "WARN")
        print(f"  [{mark}] {c.name}: {c.detail}")
    missing = sum(o.status != "loaded" for o in outcomes)
    failed = sum(not c.passed and c.blocking for c in checks)
    print(f"\n{len(outcomes)} seasons: {missing} not loaded; {failed} checks failed")
    return 1 if missing or failed else 0


def _check_teams(clean_store: CleanStore) -> int:
    registry = TeamRegistry.from_csv()
    matches = clean_store.scan("football_data", "matches").collect()
    names = set(matches["home_team"]) | set(matches["away_team"])
    unknown = registry.unknown("football_data", names)
    if unknown:
        print(registry.describe_unknown("football_data", unknown))
        return 1
    used = set(registry.aliases("football_data")[n] for n in names)
    print(f"OK: {len(names)} football-data names -> {len(used)} canonical teams")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    current = Season.containing(date.today())
    args = _build_parser(current).parse_args(argv)
    if args.command == "check-teams":
        return _check_teams(CleanStore(get_settings().data_dir / "clean"))

    seasons = [Season(year) for year in range(args.first, args.last + 1)]
    competitions = [Competition(code) for code in args.competitions]
    data_dir = get_settings().data_dir
    raw_store = RawStore(data_dir / "raw")
    if args.command == "load":
        return _load(CleanStore(data_dir / "clean"), competitions, seasons, current)

    if args.command == "fetch-raw":
        with PoliteClient() as client:
            source = FootballDataSource(client)
            outcomes = ingest_raw(source, raw_store, competitions, seasons, current)
        lines = [(o.competition, o.season, o.status, o.detail) for o in outcomes]
        failed = sum(o.status == "failed" for o in outcomes)
    else:
        clean_store = CleanStore(data_dir / "clean")
        results = clean_football_data(raw_store, clean_store, competitions, seasons)
        lines = [(r.competition, r.season, r.status, r.detail) for r in results]
        failed = sum(r.status != "cleaned" for r in results)

    for competition, season, status, detail in lines:
        print(f"{competition.value} {season.label:8} {status:11} {detail}")
    print(f"\n{len(lines)} seasons: {failed} not ok")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

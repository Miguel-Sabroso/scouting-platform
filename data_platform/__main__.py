"""Command line entry point: `uv run python -m data_platform <command>`."""

import argparse
import sys
from collections.abc import Sequence
from datetime import date

from core.domain import Competition, Season
from core.settings import get_settings
from data_platform.raw.ingest import ingest_raw
from data_platform.raw.store import RawStore
from data_platform.sources.football_data import FootballDataSource
from data_platform.sources.http import PoliteClient


def _build_parser(current: Season) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m data_platform")
    commands = parser.add_subparsers(dest="command", required=True)

    fetch = commands.add_parser("fetch-raw", help="download raw files from football-data.co.uk")
    fetch.add_argument(
        "--competitions",
        nargs="+",
        choices=[c.value for c in Competition],
        default=[c.value for c in Competition],
        help="canonical competition codes (default: all)",
    )
    fetch.add_argument(
        "--from", dest="first", type=int, default=2012, help="first season start year"
    )
    fetch.add_argument(
        "--to", dest="last", type=int, default=current.start_year, help="last season start year"
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    current = Season.containing(date.today())
    args = _build_parser(current).parse_args(argv)

    seasons = [Season(year) for year in range(args.first, args.last + 1)]
    competitions = [Competition(code) for code in args.competitions]
    store = RawStore(get_settings().data_dir / "raw")

    with PoliteClient() as client:
        outcomes = ingest_raw(FootballDataSource(client), store, competitions, seasons, current)

    for o in outcomes:
        print(f"{o.competition.value} {o.season.label:8} {o.status:9} {o.detail}")
    failed = sum(o.status == "failed" for o in outcomes)
    print(f"\n{len(outcomes)} files: {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

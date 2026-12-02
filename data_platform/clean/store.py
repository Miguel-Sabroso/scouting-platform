"""Parquet storage for the clean layer.

Layout: <root>/<source>/<table>/<competition>/<season>.parquet
e.g.    data/clean/football_data/matches/ES1/2025-26.parquet

One file per table, competition and season keeps re-cleaning a single season
cheap, and Polars can read a whole table at once with a glob.
"""

from pathlib import Path

import polars as pl

from core.domain import Competition, Season


class CleanStore:
    def __init__(self, root: Path) -> None:
        self._root = root

    def path(self, source: str, table: str, competition: Competition, season: Season) -> Path:
        return self._root / source / table / competition.value / f"{season.slug}.parquet"

    def write(
        self,
        source: str,
        table: str,
        competition: Competition,
        season: Season,
        df: pl.DataFrame,
    ) -> Path:
        """Write (or replace) one table for one season. Atomic: never leaves half a file."""
        path = self.path(source, table, competition, season)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".parquet.tmp")
        df.write_parquet(tmp)
        tmp.replace(path)
        return path

    def scan(self, source: str, table: str) -> pl.LazyFrame:
        """All seasons and competitions of one table, lazily."""
        return pl.scan_parquet(self._root / source / table / "*" / "*.parquet")

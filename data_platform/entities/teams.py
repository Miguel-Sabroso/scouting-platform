"""Team resolution from a hand-reviewed alias list.

Two files under data_platform/reference/ are the source of truth:
- teams.csv:         our canonical teams (team_id, name, parent_team_id).
- team_aliases.csv:  how each source names each team (source, alias, team_id).

Why a curated list and not fuzzy matching: there are only ~75 names, a list is
exact, and the cost of a wrong guess is high ("Murcia" and "UCAM Murcia" are two
different clubs; "Leonesa" and "Cultural Leonesa" are the same one). An unknown
name is therefore an error that stops the pipeline, with suggestions to help
whoever adds it to the list.

Team IDs are readable slugs ("real-madrid"). They never change, even if a club
is renamed, and they are the same in every rebuild of the database.
"""

import csv
import difflib
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path

import polars as pl

REFERENCE_DIR = Path(__file__).resolve().parents[1] / "reference"

_TEAM_ID = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")


@dataclass(frozen=True)
class Team:
    team_id: str
    name: str
    parent_team_id: str | None  # first team of a reserve side ("barcelona" for "barcelona-b")


class ReferenceDataError(Exception):
    """The reference files contradict themselves."""


class UnknownTeamError(Exception):
    """A source uses a team name that is not in the alias list."""


class TeamRegistry:
    def __init__(self, teams: Iterable[Team], aliases: Mapping[tuple[str, str], str]) -> None:
        self._teams: dict[str, Team] = {}
        for team in teams:
            if team.team_id in self._teams:
                raise ReferenceDataError(f"Duplicate team_id: {team.team_id}")
            self._teams[team.team_id] = team
        self._aliases = dict(aliases)
        self._validate()

    @classmethod
    def from_csv(cls, directory: Path = REFERENCE_DIR) -> "TeamRegistry":
        with (directory / "teams.csv").open(encoding="utf-8", newline="") as fh:
            teams = [
                Team(r["team_id"], r["name"], r["parent_team_id"] or None)
                for r in csv.DictReader(fh)
            ]
        aliases: dict[tuple[str, str], str] = {}
        with (directory / "team_aliases.csv").open(encoding="utf-8", newline="") as fh:
            for r in csv.DictReader(fh):
                key = (r["source"], r["alias"])
                if key in aliases:
                    raise ReferenceDataError(f"Alias listed twice: {key}")
                aliases[key] = r["team_id"]
        return cls(teams, aliases)

    def _validate(self) -> None:
        for team in self._teams.values():
            if not _TEAM_ID.match(team.team_id):
                raise ReferenceDataError(f"Invalid team_id (use a-z, 0-9, '-'): {team.team_id!r}")
            parent = team.parent_team_id
            if parent is not None:
                if parent not in self._teams:
                    raise ReferenceDataError(f"{team.team_id}: unknown parent {parent}")
                if self._teams[parent].parent_team_id is not None:
                    raise ReferenceDataError(f"{team.team_id}: parent {parent} is itself a reserve")
        for (source, alias), team_id in self._aliases.items():
            if team_id not in self._teams:
                raise ReferenceDataError(f"Alias {source}:{alias!r} points to unknown {team_id}")

    @property
    def teams(self) -> list[Team]:
        return sorted(self._teams.values(), key=lambda t: t.team_id)

    def aliases(self, source: str) -> dict[str, str]:
        """alias -> team_id for one source."""
        return {alias: tid for (src, alias), tid in self._aliases.items() if src == source}

    def unknown(self, source: str, names: Iterable[str]) -> list[str]:
        known = self.aliases(source)
        return sorted({n for n in names if n not in known})

    def resolve(self, df: pl.DataFrame, source: str, columns: Mapping[str, str]) -> pl.DataFrame:
        """Add canonical team ID columns. `columns` maps name column -> new ID column.

        Raises UnknownTeamError (listing every unknown name) instead of guessing.
        """
        names = [n for col in columns for n in df[col].drop_nulls().unique().to_list()]
        missing = self.unknown(source, names)
        if missing:
            raise UnknownTeamError(self.describe_unknown(source, missing))
        mapping = self.aliases(source)
        return df.with_columns(
            pl.col(name_col).replace_strict(mapping, return_dtype=pl.String).alias(id_col)
            for name_col, id_col in columns.items()
        )

    def describe_unknown(self, source: str, names: Iterable[str]) -> str:
        known = list(self.aliases(source)) + [t.name for t in self._teams.values()]
        lines = [f"Unknown {source} team names; add them to data_platform/reference/:"]
        for name in names:
            close = difflib.get_close_matches(name, known, n=3, cutoff=0.6)
            hint = f" (similar: {', '.join(close)})" if close else ""
            lines.append(f"  - {name!r}{hint}")
        return "\n".join(lines)

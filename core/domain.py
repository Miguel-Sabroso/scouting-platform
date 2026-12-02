"""Canonical vocabulary shared by every module (data platform, simulator, scouting)."""

from dataclasses import dataclass
from datetime import date
from enum import StrEnum


class Competition(StrEnum):
    """Competitions identified by our own canonical codes, never by a source's code."""

    LALIGA = "ES1"
    SEGUNDA = "ES2"


@dataclass(frozen=True, order=True)
class Season:
    """A season identified by the calendar year it starts in (2025 -> 2025/26)."""

    start_year: int

    def __post_init__(self) -> None:
        if not 1900 <= self.start_year <= 2100:
            raise ValueError(f"Unrealistic season start year: {self.start_year}")

    @property
    def label(self) -> str:
        """Human-readable label, e.g. '2025/26'."""
        return f"{self.start_year}/{(self.start_year + 1) % 100:02d}"

    @property
    def slug(self) -> str:
        """Filesystem-friendly label, e.g. '2025-26'."""
        return f"{self.start_year}-{(self.start_year + 1) % 100:02d}"

    @classmethod
    def containing(cls, day: date, start_month: int = 7) -> "Season":
        """Season in progress on `day`. Spanish seasons start in July/August."""
        return cls(day.year if day.month >= start_month else day.year - 1)

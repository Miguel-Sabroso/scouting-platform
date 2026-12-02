"""The `Source` interface every data source adapter implements.

A source only knows how to *download* raw data. Turning that raw data into our
canonical tables is the job of a separate cleaning step, so adding a source never
forces it to implement methods for data it does not have (football-data.co.uk,
for instance, has no players).
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from typing import ClassVar

from core.domain import Competition, Season


@dataclass(frozen=True)
class RawFile:
    """Bytes exactly as downloaded, plus where and when they came from."""

    source: str
    competition: Competition
    season: Season
    url: str
    content: bytes
    extension: str
    fetched_at: datetime


class UnexpectedContentError(Exception):
    """The source answered, but not with the kind of file we expected."""


class Source(ABC):
    """A data source we can download raw files from."""

    name: ClassVar[str]

    @abstractmethod
    def supports(self, competition: Competition, season: Season) -> bool:
        """Whether this source has data for that competition and season."""

    @abstractmethod
    def fetch_raw(self, competition: Competition, season: Season) -> RawFile:
        """Download the raw file for one competition and season."""

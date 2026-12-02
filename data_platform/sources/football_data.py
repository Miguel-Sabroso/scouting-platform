"""Adapter for football-data.co.uk: one CSV per division and season.

Each CSV holds every match of the season: result, team stats (shots, corners,
cards...) and bookmaker odds. See docs/sources_audit.md for coverage and terms.
"""

from collections.abc import Callable
from datetime import UTC, datetime
from typing import ClassVar

from core.domain import Competition, Season
from data_platform.sources.base import RawFile, Source, UnexpectedContentError
from data_platform.sources.http import PoliteClient

BASE_URL = "https://www.football-data.co.uk/mmz4281"

_DIVISIONS = {
    Competition.LALIGA: "SP1",
    Competition.SEGUNDA: "SP2",
}

# Earliest season checked during the source audit. Older files exist but have
# not been looked at.
FIRST_VERIFIED_SEASON = Season(2005)

_UTF8_BOM = b"\xef\xbb\xbf"


def _utc_now() -> datetime:
    return datetime.now(UTC)


class FootballDataSource(Source):
    """Downloads season CSVs from football-data.co.uk."""

    name: ClassVar[str] = "football_data"

    def __init__(self, client: PoliteClient, now: Callable[[], datetime] = _utc_now) -> None:
        self._client = client
        self._now = now

    @staticmethod
    def url_for(competition: Competition, season: Season) -> str:
        """E.g. LaLiga 2025/26 -> .../mmz4281/2526/SP1.csv"""
        code = f"{season.start_year % 100:02d}{(season.start_year + 1) % 100:02d}"
        return f"{BASE_URL}/{code}/{_DIVISIONS[competition]}.csv"

    def supports(self, competition: Competition, season: Season) -> bool:
        return competition in _DIVISIONS and season >= FIRST_VERIFIED_SEASON

    def fetch_raw(self, competition: Competition, season: Season) -> RawFile:
        if not self.supports(competition, season):
            raise ValueError(f"{self.name} does not cover {competition} {season.label}")
        url = self.url_for(competition, season)
        response = self._client.get(url)
        _check_is_results_csv(response.content, url)
        return RawFile(
            source=self.name,
            competition=competition,
            season=season,
            url=url,
            content=response.content,
            extension="csv",
            fetched_at=self._now(),
        )


def _check_is_results_csv(content: bytes, url: str) -> None:
    """Guard against storing an HTML error page as if it were data."""
    if not content.removeprefix(_UTF8_BOM).startswith(b"Div,"):
        preview = content[:60].decode("utf-8", errors="replace")
        raise UnexpectedContentError(
            f"{url} did not return a results CSV (starts with {preview!r})"
        )

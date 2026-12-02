from datetime import UTC, datetime

import httpx
import pytest

from core.domain import Competition, Season
from data_platform.sources.base import UnexpectedContentError
from data_platform.sources.football_data import FootballDataSource
from data_platform.sources.http import PoliteClient

FIXED_NOW = datetime(2026, 12, 2, 10, 0, tzinfo=UTC)
CSV = b"\xef\xbb\xbfDiv,Date,HomeTeam,AwayTeam,FTHG,FTAG\nSP1,15/08/2026,Alaves,Getafe,3,0\n"


def make_source(body: bytes, requested: list[str] | None = None) -> FootballDataSource:
    def handler(request: httpx.Request) -> httpx.Response:
        if requested is not None:
            requested.append(str(request.url))
        return httpx.Response(200, content=body)

    client = PoliteClient(transport=httpx.MockTransport(handler), sleep=lambda _: None)
    return FootballDataSource(client, now=lambda: FIXED_NOW)


@pytest.mark.parametrize(
    ("competition", "season", "expected"),
    [
        (Competition.LALIGA, Season(2025), "https://www.football-data.co.uk/mmz4281/2526/SP1.csv"),
        (Competition.SEGUNDA, Season(2012), "https://www.football-data.co.uk/mmz4281/1213/SP2.csv"),
        (Competition.LALIGA, Season(2009), "https://www.football-data.co.uk/mmz4281/0910/SP1.csv"),
    ],
)
def test_url_for(competition: Competition, season: Season, expected: str) -> None:
    assert FootballDataSource.url_for(competition, season) == expected


def test_fetch_raw_keeps_bytes_untouched() -> None:
    requested: list[str] = []
    source = make_source(CSV, requested)

    raw = source.fetch_raw(Competition.LALIGA, Season(2026))

    assert raw.content == CSV  # BOM included: raw means raw
    assert raw.url == requested[0] == "https://www.football-data.co.uk/mmz4281/2627/SP1.csv"
    assert raw.source == "football_data"
    assert raw.extension == "csv"
    assert raw.fetched_at == FIXED_NOW


def test_html_error_page_is_rejected() -> None:
    source = make_source(b"<!DOCTYPE html><html>Not found</html>")

    with pytest.raises(UnexpectedContentError):
        source.fetch_raw(Competition.LALIGA, Season(2026))


def test_seasons_before_the_audit_are_not_supported() -> None:
    source = make_source(CSV)

    assert source.supports(Competition.LALIGA, Season(2005))
    assert not source.supports(Competition.LALIGA, Season(2004))
    with pytest.raises(ValueError):
        source.fetch_raw(Competition.LALIGA, Season(2004))

from datetime import UTC, datetime
from pathlib import Path
from typing import ClassVar

from core.domain import Competition, Season
from data_platform.raw.ingest import ingest_raw
from data_platform.raw.store import RawStore
from data_platform.sources.base import RawFile, Source
from data_platform.sources.http import FetchError

CURRENT = Season(2026)


class FakeSource(Source):
    name: ClassVar[str] = "fake"

    def __init__(self, failing: set[Season] | None = None) -> None:
        self.calls: list[tuple[Competition, Season]] = []
        self.failing = failing or set()
        self.version = 0

    def supports(self, competition: Competition, season: Season) -> bool:
        return season >= Season(2010)

    def fetch_raw(self, competition: Competition, season: Season) -> RawFile:
        self.calls.append((competition, season))
        if season in self.failing:
            raise FetchError("HTTP 503")
        return RawFile(
            source=self.name,
            competition=competition,
            season=season,
            url="https://example.test",
            content=f"{season.label} v{self.version}".encode(),
            extension="csv",
            fetched_at=datetime(2026, 12, 2, 10, self.version, tzinfo=UTC),
        )


def run(source: FakeSource, store: RawStore, seasons: list[Season]) -> list[str]:
    outcomes = ingest_raw(source, store, [Competition.LALIGA], seasons, CURRENT)
    return [o.status for o in outcomes]


def test_first_run_downloads_everything(tmp_path: Path) -> None:
    statuses = run(FakeSource(), RawStore(tmp_path), [Season(2025), CURRENT])

    assert statuses == ["new", "new"]


def test_finished_seasons_are_downloaded_only_once(tmp_path: Path) -> None:
    store = RawStore(tmp_path)
    run(FakeSource(), store, [Season(2025)])
    source = FakeSource()

    statuses = run(source, store, [Season(2025)])

    assert statuses == ["skipped"]
    assert source.calls == []


def test_current_season_is_refetched_but_only_stored_if_changed(tmp_path: Path) -> None:
    store = RawStore(tmp_path)
    source = FakeSource()
    run(source, store, [CURRENT])

    assert run(source, store, [CURRENT]) == ["unchanged"]
    source.version = 1
    assert run(source, store, [CURRENT]) == ["new"]


def test_unsupported_seasons_are_skipped(tmp_path: Path) -> None:
    source = FakeSource()

    assert run(source, RawStore(tmp_path), [Season(2005)]) == ["skipped"]
    assert source.calls == []


def test_one_failure_does_not_stop_the_rest(tmp_path: Path) -> None:
    source = FakeSource(failing={Season(2024)})

    statuses = run(source, RawStore(tmp_path), [Season(2024), Season(2025)])

    assert statuses == ["failed", "new"]

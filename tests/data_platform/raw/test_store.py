import json
from datetime import UTC, datetime
from pathlib import Path

from core.domain import Competition, Season
from data_platform.raw.store import RawStore
from data_platform.sources.base import RawFile


def make_raw(content: bytes, hour: int) -> RawFile:
    return RawFile(
        source="football_data",
        competition=Competition.LALIGA,
        season=Season(2026),
        url="https://example.test/SP1.csv",
        content=content,
        extension="csv",
        fetched_at=datetime(2026, 12, 2, hour, 0, tzinfo=UTC),
    )


def test_save_writes_file_and_metadata(tmp_path: Path) -> None:
    stored = RawStore(tmp_path).save(make_raw(b"Div,x\n", hour=10))

    assert stored.is_new
    assert stored.path == tmp_path / "football_data" / "ES1" / "2026-27" / "20261202T100000Z.csv"
    assert stored.path.read_bytes() == b"Div,x\n"
    meta = json.loads(stored.path.with_name(stored.path.name + ".meta.json").read_text())
    assert meta["sha256"] == stored.sha256
    assert meta["url"] == "https://example.test/SP1.csv"
    assert meta["season"] == "2026/27"


def test_saving_identical_content_is_idempotent(tmp_path: Path) -> None:
    store = RawStore(tmp_path)
    first = store.save(make_raw(b"Div,x\n", hour=10))

    second = store.save(make_raw(b"Div,x\n", hour=11))

    assert not second.is_new
    assert second.path == first.path
    assert len(store.versions("football_data", Competition.LALIGA, Season(2026))) == 1


def test_changed_content_creates_a_new_version(tmp_path: Path) -> None:
    store = RawStore(tmp_path)
    first = store.save(make_raw(b"Div,x\n", hour=10))

    second = store.save(make_raw(b"Div,x\nnew match\n", hour=11))

    assert second.is_new
    assert first.path.read_bytes() == b"Div,x\n"  # the old version is untouched
    assert store.latest("football_data", Competition.LALIGA, Season(2026)) == second.path


def test_latest_is_none_when_nothing_stored(tmp_path: Path) -> None:
    assert RawStore(tmp_path).latest("football_data", Competition.LALIGA, Season(2026)) is None

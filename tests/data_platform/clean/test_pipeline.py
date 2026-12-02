from datetime import UTC, datetime
from pathlib import Path

from core.domain import Competition, Season
from data_platform.clean.pipeline import clean_football_data
from data_platform.clean.store import CleanStore
from data_platform.raw.store import RawStore
from data_platform.sources.base import RawFile

CSV = (
    b"Div,Date,HomeTeam,AwayTeam,FTHG,FTAG,FTR,PSCH,PSCD,PSCA\n"
    b"SP1,15/08/2026,Alaves,Getafe,3,0,H,2.1,3.3,3.8\n"
)


def store_raw(raw_store: RawStore, content: bytes, season: Season) -> None:
    raw_store.save(
        RawFile(
            source="football_data",
            competition=Competition.LALIGA,
            season=season,
            url="https://example.test",
            content=content,
            extension="csv",
            fetched_at=datetime(2026, 12, 3, tzinfo=UTC),
        )
    )


def test_writes_parquet_tables(tmp_path: Path) -> None:
    raw_store, clean_store = RawStore(tmp_path / "raw"), CleanStore(tmp_path / "clean")
    store_raw(raw_store, CSV, Season(2026))

    outcomes = clean_football_data(raw_store, clean_store, [Competition.LALIGA], [Season(2026)])

    assert [o.status for o in outcomes] == ["cleaned"]
    matches = clean_store.scan("football_data", "matches").collect()
    assert matches["home_team"].to_list() == ["Alaves"]
    assert clean_store.scan("football_data", "odds").collect().height == 3


def test_running_twice_gives_the_same_result(tmp_path: Path) -> None:
    raw_store, clean_store = RawStore(tmp_path / "raw"), CleanStore(tmp_path / "clean")
    store_raw(raw_store, CSV, Season(2026))
    scope = ([Competition.LALIGA], [Season(2026)])

    clean_football_data(raw_store, clean_store, *scope)
    first = clean_store.scan("football_data", "matches").collect()
    clean_football_data(raw_store, clean_store, *scope)
    second = clean_store.scan("football_data", "matches").collect()

    assert first.equals(second)
    assert second.height == 1  # overwritten, not appended


def test_missing_raw_and_broken_files_are_reported(tmp_path: Path) -> None:
    raw_store, clean_store = RawStore(tmp_path / "raw"), CleanStore(tmp_path / "clean")
    store_raw(raw_store, CSV.replace(b",H,", b",A,"), Season(2025))

    outcomes = clean_football_data(
        raw_store, clean_store, [Competition.LALIGA], [Season(2025), Season(2024)]
    )

    assert [o.status for o in outcomes] == ["failed", "missing_raw"]
    assert not list((tmp_path / "clean").rglob("*.parquet"))

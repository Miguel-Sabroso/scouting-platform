"""Raw ingestion: download what is missing or may have changed, and store it.

Policy:
- Finished seasons never change, so they are downloaded once.
- The season in progress is downloaded every run; the raw store only keeps a
  new version if the content actually changed.
- One failed download does not stop the rest; failures are reported at the end.
"""

from collections.abc import Iterable
from dataclasses import dataclass

from core.domain import Competition, Season
from data_platform.raw.store import RawStore, StoredRaw
from data_platform.sources.base import Source, UnexpectedContentError
from data_platform.sources.http import FetchError


@dataclass(frozen=True)
class IngestOutcome:
    competition: Competition
    season: Season
    status: str  # "new", "unchanged", "skipped" or "failed"
    detail: str
    stored: StoredRaw | None = None


def ingest_raw(
    source: Source,
    store: RawStore,
    competitions: Iterable[Competition],
    seasons: Iterable[Season],
    current_season: Season,
) -> list[IngestOutcome]:
    outcomes: list[IngestOutcome] = []
    season_list = list(seasons)
    for competition in competitions:
        for season in season_list:
            outcomes.append(_ingest_one(source, store, competition, season, current_season))
    return outcomes


def _ingest_one(
    source: Source,
    store: RawStore,
    competition: Competition,
    season: Season,
    current_season: Season,
) -> IngestOutcome:
    if not source.supports(competition, season):
        return IngestOutcome(competition, season, "skipped", f"not covered by {source.name}")
    if season < current_season and store.latest(source.name, competition, season) is not None:
        return IngestOutcome(competition, season, "skipped", "finished season already stored")
    try:
        stored = store.save(source.fetch_raw(competition, season))
    except (FetchError, UnexpectedContentError) as exc:
        return IngestOutcome(competition, season, "failed", str(exc))
    status = "new" if stored.is_new else "unchanged"
    return IngestOutcome(competition, season, status, str(stored.path), stored)

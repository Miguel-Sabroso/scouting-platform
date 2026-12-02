"""Immutable storage for raw downloads.

Layout: <root>/<source>/<competition>/<season>/<fetched_at>.<ext>
plus a sidecar <file>.meta.json with the URL, timestamp and SHA-256.

Rules:
- A stored file is never modified or overwritten.
- Saving content identical to the latest stored version stores nothing new, so
  downloading the same season twice is idempotent.
"""

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

from core.domain import Competition, Season
from data_platform.sources.base import RawFile

_META_SUFFIX = ".meta.json"


@dataclass(frozen=True)
class StoredRaw:
    path: Path
    sha256: str
    is_new: bool


class RawStore:
    def __init__(self, root: Path) -> None:
        self._root = root

    def _directory(self, source: str, competition: Competition, season: Season) -> Path:
        return self._root / source / competition.value / season.slug

    def versions(self, source: str, competition: Competition, season: Season) -> list[Path]:
        """All stored versions, oldest first (file names start with a sortable timestamp)."""
        directory = self._directory(source, competition, season)
        if not directory.exists():
            return []
        return sorted(
            p for p in directory.iterdir() if p.is_file() and not p.name.endswith(_META_SUFFIX)
        )

    def latest(self, source: str, competition: Competition, season: Season) -> Path | None:
        versions = self.versions(source, competition, season)
        return versions[-1] if versions else None

    def save(self, raw: RawFile) -> StoredRaw:
        digest = hashlib.sha256(raw.content).hexdigest()
        latest = self.latest(raw.source, raw.competition, raw.season)
        if latest is not None and _read_sha256(latest) == digest:
            return StoredRaw(path=latest, sha256=digest, is_new=False)

        directory = self._directory(raw.source, raw.competition, raw.season)
        directory.mkdir(parents=True, exist_ok=True)
        stamp = raw.fetched_at.strftime("%Y%m%dT%H%M%SZ")
        path = directory / f"{stamp}.{raw.extension}"
        # "xb" fails if the file already exists: raw data is never overwritten.
        with path.open("xb") as fh:
            fh.write(raw.content)
        metadata = {
            "source": raw.source,
            "competition": raw.competition.value,
            "season": raw.season.label,
            "url": raw.url,
            "fetched_at": raw.fetched_at.isoformat(),
            "sha256": digest,
            "size_bytes": len(raw.content),
        }
        with _meta_path(path).open("x", encoding="utf-8") as fh:
            json.dump(metadata, fh, indent=2)
        return StoredRaw(path=path, sha256=digest, is_new=True)


def _meta_path(path: Path) -> Path:
    return path.with_name(path.name + _META_SUFFIX)


def _read_sha256(path: Path) -> str:
    with _meta_path(path).open(encoding="utf-8") as fh:
        return str(json.load(fh)["sha256"])

from datetime import date

import pytest

from core.domain import Season


def test_season_labels() -> None:
    season = Season(2025)

    assert season.label == "2025/26"
    assert season.slug == "2025-26"


def test_season_label_across_century() -> None:
    assert Season(1999).label == "1999/00"


@pytest.mark.parametrize(
    ("day", "expected"),
    [
        (date(2026, 12, 2), Season(2026)),  # mid-season
        (date(2027, 5, 30), Season(2026)),  # end of season, next calendar year
        (date(2027, 7, 1), Season(2027)),  # pre-season of the next one
    ],
)
def test_season_containing(day: date, expected: Season) -> None:
    assert Season.containing(day) == expected


def test_seasons_are_ordered() -> None:
    assert Season(2012) < Season(2026)


def test_unrealistic_season_is_rejected() -> None:
    with pytest.raises(ValueError):
        Season(25)

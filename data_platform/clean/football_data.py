"""Clean a football-data.co.uk season CSV into three normalized tables.

- matches:    one row per match (date, teams as named by the source, goals).
- team_stats: one row per team and match (shots, corners, cards, xG...).
- odds:       one row per match, bookmaker, market and outcome (closing odds only).

Team names stay exactly as football-data writes them ("Ath Madrid"); turning
them into our canonical team IDs is the next step (entity resolution).

Parsing rules:
- Every column is read as text and cast explicitly. Type inference would
  silently guess, and a wrong guess (e.g. "1.5" in an integer column) would
  only show up much later.
- Casts are strict: a value that does not fit is an error, not a null.
- Columns that only exist in some seasons (shots, xG, some odds) become nulls
  when missing, so every season produces the same schema.
"""

from dataclasses import dataclass
from typing import Final

import polars as pl

from core.domain import Competition, Season

MATCH_KEY: Final = ["competition", "season", "match_date", "home_team", "away_team"]

_REQUIRED: Final = ["Date", "HomeTeam", "AwayTeam", "FTHG", "FTAG", "FTR"]


@dataclass(frozen=True)
class _Stat:
    name: str  # our column name
    home: str  # football-data column for the home team
    away: str  # football-data column for the away team
    dtype: type[pl.DataType]


_TEAM_STATS: Final = [
    _Stat("shots", "HS", "AS", pl.Int64),
    _Stat("shots_on_target", "HST", "AST", pl.Int64),
    _Stat("corners", "HC", "AC", pl.Int64),
    _Stat("fouls", "HF", "AF", pl.Int64),
    _Stat("yellow_cards", "HY", "AY", pl.Int64),
    _Stat("red_cards", "HR", "AR", pl.Int64),
    _Stat("xg", "HxG", "AxG", pl.Float64),
]

# Closing odds only (decided in 1a). Key: (bookmaker, market, outcome).
_ODDS: Final = {
    ("pinnacle", "1x2", "home"): "PSCH",
    ("pinnacle", "1x2", "draw"): "PSCD",
    ("pinnacle", "1x2", "away"): "PSCA",
    ("market_avg", "1x2", "home"): "AvgCH",
    ("market_avg", "1x2", "draw"): "AvgCD",
    ("market_avg", "1x2", "away"): "AvgCA",
    ("pinnacle", "ou_2.5", "over"): "PC>2.5",
    ("pinnacle", "ou_2.5", "under"): "PC<2.5",
    ("market_avg", "ou_2.5", "over"): "AvgC>2.5",
    ("market_avg", "ou_2.5", "under"): "AvgC<2.5",
}


class CleaningError(Exception):
    """The raw file breaks an assumption the cleaning relies on."""


@dataclass(frozen=True)
class CleanTables:
    matches: pl.DataFrame
    team_stats: pl.DataFrame
    odds: pl.DataFrame
    dropped_blank_rows: int
    dropped_odds: int = 0  # prices <= 1: the source's way of saying "no odds"
    nulled_shot_pairs: int = 0  # rows with more shots on target than shots


def clean_season(content: bytes, competition: Competition, season: Season) -> CleanTables:
    """Turn the raw CSV bytes of one season into clean tables. Pure: no disk access."""
    df = _read_as_text(content)
    _check_required_columns(df)

    blank = df["HomeTeam"].is_null()
    dropped = int(blank.sum())
    df = df.filter(~blank)

    df = df.with_columns(
        pl.lit(competition.value).alias("competition"),
        pl.lit(season.start_year, dtype=pl.Int32).alias("season"),
        _parse_date(pl.col("Date")).alias("match_date"),
        pl.col("HomeTeam").str.strip_chars().alias("home_team"),
        pl.col("AwayTeam").str.strip_chars().alias("away_team"),
    )
    _check_dates_parsed(df)

    odds = _odds(df)
    # A decimal price of 1 or less is impossible (you would get back at most your
    # stake). football-data writes 0 when a bookmaker has no price, so it means
    # "missing", not a price.
    real_price = pl.col("price") > 1

    stats = _team_stats(df)
    # More shots on target than shots is impossible, and we cannot tell which of
    # the two numbers is wrong, so both become "unknown" for that team and match.
    impossible = pl.col("shots_on_target") > pl.col("shots")
    nulled = stats.filter(impossible).height
    stats = stats.with_columns(
        pl.when(impossible).then(None).otherwise(pl.col(c)).alias(c)
        for c in ("shots", "shots_on_target")
    )

    return CleanTables(
        matches=_matches(df),
        team_stats=stats,
        odds=odds.filter(real_price),
        dropped_blank_rows=dropped,
        dropped_odds=odds.height - odds.filter(real_price).height,
        nulled_shot_pairs=nulled,
    )


def _read_as_text(content: bytes) -> pl.DataFrame:
    df = pl.read_csv(content, infer_schema=False)
    # The file starts with a UTF-8 BOM that would otherwise stick to "Div".
    return df.rename({c: c.lstrip("﻿") for c in df.columns})


def _check_required_columns(df: pl.DataFrame) -> None:
    missing = [c for c in _REQUIRED if c not in df.columns]
    if missing:
        raise CleaningError(f"Missing required columns: {missing}")


def _parse_date(col: pl.Expr) -> pl.Expr:
    # Until 2017/18 dates are dd/mm/yy; from 2018/19 dd/mm/yyyy.
    return (
        pl.when(col.str.len_chars() == 8)
        .then(col.str.to_date("%d/%m/%y", strict=False))
        .otherwise(col.str.to_date("%d/%m/%Y", strict=False))
    )


def _check_dates_parsed(df: pl.DataFrame) -> None:
    bad = df.filter(pl.col("match_date").is_null())["Date"].to_list()
    if bad:
        raise CleaningError(f"Unparseable dates: {bad[:5]}")


def _optional(df: pl.DataFrame, column: str, dtype: type[pl.DataType]) -> pl.Expr:
    """The column cast strictly, or a typed null if this season does not have it."""
    if column in df.columns:
        return pl.col(column).str.strip_chars().cast(dtype, strict=True)
    return pl.lit(None, dtype=dtype)


def _matches(df: pl.DataFrame) -> pl.DataFrame:
    kickoff = (
        pl.col("Time").str.to_time("%H:%M", strict=True)
        if "Time" in df.columns
        else pl.lit(None, dtype=pl.Time)
    )
    matches = df.select(
        *MATCH_KEY,
        kickoff.alias("kickoff_time"),
        pl.col("FTHG").cast(pl.Int64, strict=True).alias("home_goals"),
        pl.col("FTAG").cast(pl.Int64, strict=True).alias("away_goals"),
        _optional(df, "HTHG", pl.Int64).alias("home_goals_ht"),
        _optional(df, "HTAG", pl.Int64).alias("away_goals_ht"),
        pl.col("FTR").alias("result"),
    )
    _check_result_matches_goals(matches)
    return matches.drop("result")


def _check_result_matches_goals(matches: pl.DataFrame) -> None:
    expected = (
        pl.when(pl.col("home_goals") > pl.col("away_goals"))
        .then(pl.lit("H"))
        .when(pl.col("home_goals") < pl.col("away_goals"))
        .then(pl.lit("A"))
        .otherwise(pl.lit("D"))
    )
    wrong = matches.filter(expected != pl.col("result"))
    if wrong.height:
        rows = wrong.select("match_date", "home_team", "away_team", "result").rows()
        raise CleaningError(f"FTR does not match the score in {wrong.height} rows: {rows[:3]}")


def _team_stats(df: pl.DataFrame) -> pl.DataFrame:
    home = df.select(
        *MATCH_KEY,
        pl.lit("home").alias("side"),
        pl.col("home_team").alias("team"),
        *(_optional(df, s.home, s.dtype).alias(s.name) for s in _TEAM_STATS),
    )
    away = df.select(
        *MATCH_KEY,
        pl.lit("away").alias("side"),
        pl.col("away_team").alias("team"),
        *(_optional(df, s.away, s.dtype).alias(s.name) for s in _TEAM_STATS),
    )
    return pl.concat([home, away]).sort([*MATCH_KEY, "side"])


def _odds(df: pl.DataFrame) -> pl.DataFrame:
    parts = [
        df.select(
            *MATCH_KEY,
            pl.lit(bookmaker).alias("bookmaker"),
            pl.lit(market).alias("market"),
            pl.lit(outcome).alias("outcome"),
            pl.col(column).str.strip_chars().cast(pl.Float64, strict=True).alias("price"),
        )
        for (bookmaker, market, outcome), column in _ODDS.items()
        if column in df.columns
    ]
    if not parts:
        return _empty_odds()
    return pl.concat(parts).filter(pl.col("price").is_not_null())


def _empty_odds() -> pl.DataFrame:
    return pl.DataFrame(
        schema={
            "competition": pl.String,
            "season": pl.Int32,
            "match_date": pl.Date,
            "home_team": pl.String,
            "away_team": pl.String,
            "bookmaker": pl.String,
            "market": pl.String,
            "outcome": pl.String,
            "price": pl.Float64,
        }
    )

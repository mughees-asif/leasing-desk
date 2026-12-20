"""Compare a home with what people recently paid for similar ones nearby.

Returns figures only when there are enough recent records, and always the records behind them.
"""

from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from statistics import quantiles
from typing import Literal

import duckdb

from .places import Place, normalise

MIN_RECORDS = 10
WINDOW_DAYS = 365
SIZE_TOLERANCE = 0.20
MAX_DATA_AGE_DAYS = 90
SOURCE = "Source: Dubai Land Department, Rent Contracts, Dubai Open Data Licence"

# Contracts can be registered before they start, so a later start does not mean a newer file.
NEWEST = """
SELECT max(start_date) FROM read_parquet($store)
WHERE start_date <= $as_of AND start_date <= published
"""

SIMILAR = """
SELECT record_id, start_date, annual_aed, project
FROM read_parquet($store)
WHERE CASE WHEN $kind = 'community' THEN community ELSE area END IN (SELECT unnest($names))
  AND bedrooms = $bedrooms
  AND home_type = $home_type
  AND start_date > $after AND start_date <= $as_of
  AND ($size::DOUBLE IS NULL OR abs(size_sqm - $size) <= $size * $tolerance)
ORDER BY start_date DESC, record_id
"""


@dataclass(frozen=True)
class RentQuery:
    place: Place
    bedrooms: int
    home_type: Literal["flat", "villa"]
    as_of: date
    project: str | None = None
    size_sqm: float | None = None

    def __post_init__(self) -> None:
        if self.bedrooms < 0:
            raise ValueError("bedrooms cannot be negative")
        if self.size_sqm is not None and self.size_sqm <= 0:
            raise ValueError("size_sqm must be more than zero")


@dataclass(frozen=True)
class RentComparison:
    """`count` is the records found at the widest level tried. Figures are None unless `ok`."""

    status: Literal["ok", "too_few", "out_of_date"]
    count: int
    level: Literal["project", "place"] | None = None
    median_aed: int | None = None
    p25_aed: int | None = None
    p75_aed: int | None = None
    earliest_start: date | None = None
    latest_start: date | None = None
    record_ids: tuple[str, ...] = ()
    source: str = SOURCE


def compare_rents(store: Path, query: RentQuery) -> RentComparison:
    with duckdb.connect() as con:
        found = {"store": str(store), "as_of": query.as_of}
        newest = con.execute(NEWEST, found).fetchall()[0][0]
        records = con.execute(
            SIMILAR,
            found
            | {
                "kind": query.place.kind,
                "names": list(query.place.register_names),
                "bedrooms": query.bedrooms,
                "home_type": query.home_type,
                "after": query.as_of - timedelta(days=WINDOW_DAYS),
                "size": query.size_sqm,
                "tolerance": SIZE_TOLERANCE,
            },
        ).fetchall()

    if newest is None or (query.as_of - newest).days > MAX_DATA_AGE_DAYS:
        return RentComparison("out_of_date", len(records))

    if wanted := normalise(query.project or ""):
        same_project = [record for record in records if normalise(record[3] or "") == wanted]
        if len(same_project) >= MIN_RECORDS:
            return _summarise("project", same_project)
    if len(records) >= MIN_RECORDS:
        return _summarise("place", records)
    return RentComparison("too_few", len(records))


def _summarise(level: Literal["project", "place"], records: list[tuple]) -> RentComparison:
    p25, median, p75 = quantiles([record[2] for record in records], n=4, method="inclusive")
    return RentComparison(
        status="ok",
        count=len(records),
        level=level,
        median_aed=round(median),
        p25_aed=round(p25),
        p75_aed=round(p75),
        earliest_start=records[-1][1],
        latest_start=records[0][1],
        record_ids=tuple(record[0] for record in records),
    )

"""Decide whether an imported rent file is good enough to base price comparisons on."""

from dataclasses import dataclass
from datetime import date
from pathlib import Path

import duckdb

from .compare import SOURCE, RentComparison, RentQuery, compare_rents
from .importer import ImportReport
from .places import resolve_place

PLACE_NAMES = (
    "Dubai Marina",
    "JLT",
    "JVC",
    "Downtown Dubai",
    "Business Bay",
    "JBR",
    "Palm Jumeirah",
    "The Greens",
    "Dubai Silicon Oasis",
    "International City",
    "Al Barsha First",
    "Al Nahda Second",
)
BEDROOMS = (1, 2)
MIN_CELLS = 20
MAX_LAG_DAYS = 45


@dataclass(frozen=True)
class DataReport:
    passed: bool
    reasons: tuple[str, ...]
    coverage: float
    # place, bedrooms, status, days looked back, records, median
    cells: tuple[tuple[str, int, str, int | None, int, int | None], ...]
    project_named_share: float
    newest_start: date | None


def build_report(store: Path, imported: ImportReport) -> DataReport:
    """Check freshness and coverage as of the day the file was published."""
    with duckdb.connect() as con:
        project_share = con.execute(
            "SELECT coalesce(avg((project IS NOT NULL)::INT), 0) FROM read_parquet($store)",
            {"store": str(store)},
        ).fetchall()[0][0]

    newest, loaded_on = imported.newest_start, imported.loaded_on
    if newest is None:
        reason = "No contract had started when the file was published."
        return DataReport(False, (reason,), 0.0, (), project_share, newest)

    results: list[tuple[str, int, RentComparison]] = []
    for name in PLACE_NAMES:
        place = resolve_place(name)
        for bedrooms in BEDROOMS:
            query = RentQuery(place, bedrooms, "flat", as_of=loaded_on)
            results.append((place.name, bedrooms, compare_rents(store, query)))

    enough = sum(result.status == "ok" for _, _, result in results)
    out_of_date = any(result.status == "out_of_date" for _, _, result in results)
    lag = (loaded_on - newest).days
    reasons = []
    if lag > MAX_LAG_DAYS:
        reasons.append(
            f"The newest contract is {lag} days older than the file; limit is {MAX_LAG_DAYS}."
        )
    if enough < MIN_CELLS and not out_of_date:
        reasons.append(
            f"Only {enough} of {len(results)} place and size checks have enough records;"
            f" need {MIN_CELLS}."
        )
    return DataReport(
        passed=not reasons,
        reasons=tuple(reasons),
        coverage=enough / len(results),
        cells=tuple(
            (name, beds, r.status, r.window_days, r.count, r.median_aed)
            for name, beds, r in results
        ),
        project_named_share=project_share,
        newest_start=newest,
    )


def to_markdown(report: DataReport, imported: ImportReport) -> str:
    """Counts and medians only, never individual records."""
    dropped = sorted(imported.dropped.items(), key=lambda item: -item[1])
    return "\n".join(
        [
            "# Rent records: data check",
            "",
            f"**Result: {'Pass' if report.passed else 'Fail'}**",
            "",
            *(f"- {reason}" for reason in report.reasons),
            *([""] if report.reasons else []),
            "| Measure | Value |",
            "|---|---|",
            f"| File published | {imported.loaded_on} |",
            f"| Newest contract start | {report.newest_start or 'none'} |",
            f"| Rows read | {imported.rows_read:,} |",
            f"| Lines not matched to a row | {imported.unmatched_lines:,} |",
            f"| Rows kept | {imported.rows_kept:,} |",
            f"| Place and size checks with enough records | {report.coverage:.0%} |",
            f"| Kept contracts that name a project | {report.project_named_share:.0%} |",
            "",
            "## Why rows were dropped",
            "",
            "| Reason | Rows |",
            "|---|---|",
            *(f"| {reason} | {count:,} |" for reason, count in dropped),
            "",
            "## Flats, new contracts",
            "",
            "| Place | Bedrooms | Days looked back | Contracts | Median, AED a year |",
            "|---|---|---|---|---|",
            *(
                f"| {place} | {beds} | {days or '-'} | {count:,} | {_result(status, median)} |"
                for place, beds, status, days, count, median in report.cells
            ),
            "",
            f"{SOURCE}. Not endorsed by the department.",
            "",
        ]
    )


def _result(status: str, median: int | None) -> str:
    return status.replace("_", " ") if median is None else f"{median:,}"

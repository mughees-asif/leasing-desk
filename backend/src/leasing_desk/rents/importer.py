"""Turn the official Rent Contracts download into a small file of comparable rents.

The download comes from https://data.dubai/en/l/468586, as one CSV or several parts, gzipped or not.
Only new, year-long, single-home residential contracts are kept. Every dropped row is counted, and
the import stops, leaving any earlier output alone, if the file looks damaged or has a new shape.
"""

import csv
import gzip
import os
import tempfile
import zlib
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import duckdb

SUB_TYPES = Path(__file__).parent / "reference" / "ejari_property_sub_type.csv"

REQUIRED_COLUMNS = (
    "contract_id",
    "line_number",
    "contract_reg_type_id",
    "contract_start_date",
    "contract_end_date",
    "annual_amount",
    "no_of_prop",
    "ejari_property_type_id",
    "ejari_property_sub_type_id",
    "property_usage_en",
    "project_name_en",
    "master_project_en",
    "area_name_en",
    "actual_area",
    "load_timestamp",
)

# Line breaks inside quoted names are normal but rare. More than this points to a damaged file.
MAX_UNMATCHED_SHARE = 0.001
MIN_UNMATCHED_TO_STOP = 5

# Everything is read as text, so one bad value becomes a counted drop instead of a failed import.
CONVERT = """
SELECT
    $part::INTEGER AS part,
    row_number() OVER () AS line,
    nullif(trim(contract_id), '') AS contract_id,
    nullif(trim(line_number), '') AS line_number,
    try_strptime(trim(contract_start_date), ['%Y-%m-%d', '%d-%m-%Y'])::DATE AS start_date,
    try_strptime(trim(contract_end_date), ['%Y-%m-%d', '%d-%m-%Y'])::DATE AS end_date,
    try_cast(annual_amount AS DOUBLE) AS annual_aed,
    try_cast(contract_reg_type_id AS DOUBLE) AS reg_type,
    try_cast(no_of_prop AS DOUBLE) AS homes,
    try_cast(ejari_property_type_id AS DOUBLE) AS type_id,
    try_cast(ejari_property_sub_type_id AS DOUBLE) AS sub_type_id,
    trim(property_usage_en) AS usage,
    CASE WHEN try_cast(actual_area AS DOUBLE) > 0
         THEN try_cast(actual_area AS DOUBLE) END AS size_sqm,
    nullif(trim(project_name_en), '') AS project,
    nullif(trim(master_project_en), '') AS community,
    nullif(trim(area_name_en), '') AS area,
    try_cast(load_timestamp AS TIMESTAMP) AS loaded_at
FROM read_csv(
    $path, columns = $columns, auto_detect = false, header = true,
    delim = ',', quote = '"', escape = '"', store_rejects = true
)
"""

LOAD_SUB_TYPES = """
CREATE TABLE sub_types AS
SELECT id::DOUBLE AS sub_type_id, bedrooms::INTEGER AS bedrooms
FROM read_csv($path, header = true, all_varchar = true)
WHERE id IS NOT NULL AND bedrooms IS NOT NULL
"""

# The first matching reason wins, so the counts add up to the rows read.
CLASSIFY = """
CREATE TABLE classified AS
WITH several_lines AS (
    SELECT contract_id, true AS has_several_lines FROM converted
    GROUP BY contract_id HAVING min(line_number) <> max(line_number)
), typed AS (
    SELECT c.*, has_several_lines,
           c.contract_id || '-' || line_number AS record_id,
           coalesce(s.bedrooms, CASE WHEN type_id = 903 THEN 0 END) AS bedrooms
    FROM converted c
    LEFT JOIN sub_types s USING (sub_type_id)
    LEFT JOIN several_lines m ON m.contract_id = c.contract_id
), checked AS (
    SELECT *, CASE
        WHEN record_id IS NULL THEN 'no_record_id'
        WHEN usage IS DISTINCT FROM 'Residential' THEN 'not_residential'
        WHEN type_id IS NULL OR type_id NOT IN (841, 842, 903) THEN 'not_flat_or_villa'
        WHEN reg_type IS DISTINCT FROM 1 THEN 'renewal'
        -- The yearly amount covers the whole contract, so either sign of several homes drops it.
        WHEN homes IS DISTINCT FROM 1 OR has_several_lines THEN 'several_properties'
        WHEN bedrooms IS NULL THEN 'bedrooms_unknown'
        WHEN coalesce(end_date - start_date NOT BETWEEN 330 AND 400, true) THEN 'not_about_a_year'
        WHEN coalesce(annual_aed NOT BETWEEN 10000 AND 5000000, true) THEN 'amount_out_of_range'
        WHEN start_date < $since THEN 'too_old'
    END AS reason
    FROM typed
)
SELECT * REPLACE (CASE
    WHEN reason IS NOT NULL THEN reason
    WHEN row_number() OVER (
        PARTITION BY record_id, reason ORDER BY loaded_at DESC NULLS LAST, part, line
    ) > 1 THEN 'duplicate'
END AS reason)
FROM checked
"""

KEPT = """
SELECT record_id, start_date, annual_aed, bedrooms,
       CASE WHEN type_id = 841 THEN 'villa' ELSE 'flat' END AS home_type,
       size_sqm, project, community, area, $published::DATE AS published
FROM classified WHERE reason IS NULL
ORDER BY community, area, start_date, record_id
"""


@dataclass(frozen=True)
class ImportReport:
    rows_read: int
    rows_kept: int
    dropped: dict[str, int]
    newest_start: date | None  # newest start that is not after loaded_on
    loaded_on: date  # when the portal published the file
    unmatched_lines: int  # lines in the files beyond one for each row


class SourceFormatError(ValueError):
    """The download is damaged, or is not in the shape this importer needs."""


def import_rents(sources: list[Path], out: Path, *, since: date) -> ImportReport:
    """Write contracts starting on or after `since` to `out`, replacing it only on success."""
    out.parent.mkdir(parents=True, exist_ok=True)
    with (
        tempfile.TemporaryDirectory(dir=out.parent, prefix=".rents-") as work,
        duckdb.connect(str(Path(work) / "work.duckdb")) as con,
    ):
        headers = [_read_header(source) for source in sources]
        lines = sum(_count_rows_by_line(source) for source in sources)
        # One part at a time, because parts may order their columns differently.
        for part, (source, header) in enumerate(zip(sources, headers, strict=True)):
            target = "INSERT INTO converted" if part else "CREATE TABLE converted AS"
            columns = dict.fromkeys(header, "VARCHAR")
            con.execute(
                f"{target} {CONVERT}", {"part": part, "path": str(source), "columns": columns}
            )
        con.execute(LOAD_SUB_TYPES, {"path": str(SUB_TYPES)})
        con.execute(CLASSIFY, {"since": since})

        unreadable = _scalar(
            con, "SELECT count(*) FROM (SELECT DISTINCT scan_id, file_id, line FROM reject_errors)"
        )
        dropped = dict(
            con.execute(
                "SELECT reason, count(*) FROM classified WHERE reason IS NOT NULL GROUP BY reason"
            ).fetchall()
        )
        if unreadable:
            dropped["unreadable"] = unreadable
        kept = _scalar(con, "SELECT count(*) FROM classified WHERE reason IS NULL")
        rows_read = kept + sum(dropped.values())
        loaded_on = _scalar(con, "SELECT max(loaded_at)::DATE FROM converted")
        unmatched = max(0, lines - rows_read)
        if unmatched > max(MIN_UNMATCHED_TO_STOP, lines * MAX_UNMATCHED_SHARE):
            raise SourceFormatError(
                f"{unmatched:,} lines could not be matched to rows. The file may be damaged;"
                " a stray quote mark can hide the rows after it."
            )
        if not kept:
            reasons = ", ".join(f"{reason}: {count:,}" for reason, count in dropped.items())
            raise SourceFormatError(f"No usable contracts. Dropped {reasons or 'nothing'}.")
        if loaded_on is None:
            raise SourceFormatError("No date could be read from load_timestamp.")
        newest_start = _scalar(
            con,
            "SELECT max(start_date) FROM classified WHERE reason IS NULL AND start_date <= $day",
            {"day": loaded_on},
        )

        finished = Path(work) / "rents.parquet"
        con.sql(KEPT, params={"published": loaded_on}).write_parquet(
            str(finished), compression="zstd"
        )
        os.replace(finished, out)

    return ImportReport(
        rows_read=rows_read,
        rows_kept=kept,
        dropped=dropped,
        newest_start=newest_start,
        loaded_on=loaded_on,
        unmatched_lines=unmatched,
    )


def _read_header(source: Path) -> list[str]:
    opener = gzip.open if source.suffix == ".gz" else open
    # A bad character further down must not stop the header from being read.
    with opener(source, "rt", encoding="utf-8-sig", errors="replace", newline="") as file:
        header = next(csv.reader(file), [])
    missing = [name for name in REQUIRED_COLUMNS if name not in header]
    if missing:
        raise SourceFormatError(f"{source.name} is missing: {', '.join(missing)}")
    return header


def _count_rows_by_line(source: Path) -> int:
    """Count lines after the header, independently of the CSV reader."""
    opener = gzip.open if source.suffix == ".gz" else open
    count, last = 0, b"\n"
    try:
        with opener(source, "rb") as file:
            while chunk := file.read(1 << 20):
                count += chunk.count(b"\n")
                last = chunk[-1:]
    except (EOFError, zlib.error, gzip.BadGzipFile) as error:
        raise SourceFormatError(
            f"{source.name} is incomplete or damaged. Download it again."
        ) from error
    return count - 1 + (last != b"\n")


def _scalar(con: duckdb.DuckDBPyConnection, sql: str, params: dict | None = None):
    return con.execute(sql, params or {}).fetchall()[0][0]

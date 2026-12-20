# Rent Records Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Given a place, bedrooms and home type, return what people recently paid in Dubai, with the records behind the figure, or say there are too few records.

**Architecture:** A command turns the official Rent Contracts download into a small Parquet file of clean, comparable contracts. A query module reads that file with DuckDB and returns a typed comparison. A place resolver translates market names ("JLT") into the names the register uses. No LLM is involved in this plan.

**Tech Stack:** Python 3.12+, uv, DuckDB, pytest, ruff, pre-commit, gitleaks, GitHub Actions.

**Spec:** `docs/superpowers/specs/2026-12-20-leasing-desk-design.md`

This is plan 1 of 5. Next: (2) thin end-to-end version, (3) agent and evidence, (4) evaluation, (5) public demo. The pilot and second brokerage follow the demo.

## Global Constraints

- Rentals only, Dubai only, long lets only.
- "If there are too few comparable rents, it says so and gives no comparison."
- "Secrets, real customer data and pilot details never go in this public repo."
- No scraping. The register is downloaded by a person from https://data.dubai/en/l/468586. Never call the Land Department search form or its gateway from code, because the form is protected by a captcha.
- The downloaded file and the Parquet file stay out of git (`data/` is ignored). Test fixtures contain made-up rows only.
- Every user-facing rent figure carries: `Source: Dubai Land Department, Rent Contracts, Dubai Open Data Licence`. Nothing may suggest the department endorses this project.
- All amounts are AED per year. All sizes are square metres.
- Backend code lives in `backend/`. `web/` arrives in plan 2.

## Known facts about the source

First taken from public guides by Taza (CC BY 4.0), then confirmed on the file published 18 December 2026, except for the place names in the fifth point, which are confirmed only for the 12 places in the report.

- 10,842,776 rows in 11 equal parts named like `rent_contracts_2026-12-18_19-04-11_0001.csv`. Rows are spread across parts at random, so one part looks like a small version of the whole.
- Dates are `yyyy-mm-dd`, although the portal says `dd-mm-yyyy`.
- One row is one property in one contract. The key is `contract_id` + `line_number`.
- **There is no building name.** The most precise location is `project_name_en`, then `master_project_en`, then `area_name_en`.
- Register names differ from market names: JLT is "DMCC Master Community"; Dubai Marina the community is "Dubai Marina", but its area is "Marsa Dubai".
- "Residential" usage includes labour accommodation, so property type must be filtered too.

## Review Focus

1. Ambiguous or unknown place ("Al Barsha", "Marinaa"): return nothing rather than guess a nearby place. (Task 3)
2. Old download: when the newest contract is months old, return `too_few`, never a comparison presented as current. (Task 4)
3. Renamed or missing column in a new download: stop, name the missing column, leave the previous Parquet file untouched. (Task 2)
4. Short or multi-property contracts whose annual figure misleads: excluded and counted. (Task 2)
5. Unknown size in the register (`0` or empty) when the caller gives a size: never treated as a size match. (Task 4)

## File Structure

| File | Responsibility |
|---|---|
| `backend/pyproject.toml` | Package `leasing_desk`, dependencies, `leasing-desk` command, ruff and pytest settings |
| `scripts/check_private_data.py` | Blocks UAE phone numbers in committed files |
| `.pre-commit-config.yaml`, `.github/workflows/ci.yml` | Run the checks locally and on every change |
| `backend/src/leasing_desk/rents/importer.py` | Download to clean Parquet, with a count for every dropped row |
| `backend/src/leasing_desk/rents/places.py` | Market name to register name |
| `backend/src/leasing_desk/rents/compare.py` | The rent comparison |
| `backend/src/leasing_desk/rents/report.py` | Go or no-go report on the real file |
| `backend/src/leasing_desk/cli.py` | `rents import`, `rents report` |
| `backend/src/leasing_desk/rents/reference/` | Taza code and name lists, our alias list, `NOTICE` |
| `backend/tests/rents/` | Tests and `make_csv`, the made-up row builder |

---

### Task 1: Repo foundations and the private-data check

**Files:**
- Create: `README.md`, `LICENSE` (MIT), `.gitignore`, `.pre-commit-config.yaml`, `.github/workflows/ci.yml`, `backend/pyproject.toml`, `backend/src/leasing_desk/__init__.py`, `scripts/check_private_data.py`
- Test: `backend/tests/test_check_private_data.py`

**Interfaces:**
- Produces: `find_phone_numbers(text: str) -> list[str]` and `main(argv: list[str]) -> int` (0 clean, 1 found) in `scripts/check_private_data.py`.

- [ ] **Step 1: Write the failing tests.** Build numbers by joining strings, so the test file passes its own check.

```python
MOBILE = "50" + "1234567"

@pytest.mark.parametrize("text", [
    "+971" + MOBILE, "00971" + MOBILE, "0" + MOBILE,
    "+971 50 " + "123 4567", "050-" + "123-4567", "wa.me/971" + MOBILE,
])
def test_finds_uae_mobile_numbers(text):
    assert len(find_phone_numbers(f"call {text} now")) == 1

@pytest.mark.parametrize("text", ["AED 130,000", "contract 20501234567890", "2026-12-20", "0.0501234567"])
def test_ignores_other_numbers(text):
    assert find_phone_numbers(text) == []

def test_main_reports_file_and_line_but_not_the_number(tmp_path, capsys):
    f = tmp_path / "a.md"; f.write_text("ok\n0" + MOBILE + "\n")
    assert main([str(f)]) == 1
    out = capsys.readouterr().out
    assert "a.md:2" in out and MOBILE not in out
```

- [ ] **Step 2: Run them.** `cd backend && uv run pytest tests/test_check_private_data.py -v`. Expected: FAIL, module not found.
- [ ] **Step 3: Implement `scripts/check_private_data.py`** with the standard library only. UAE mobile prefixes are 50, 52, 54, 55, 56 and 58. Skip files that are not UTF-8.
- [ ] **Step 4: Run them.** Expected: PASS.
- [ ] **Step 5: Add the hooks and CI.** Pre-commit: gitleaks, the phone check, ruff, and a 1 MB file size limit. CI on pushes and pull requests, with read-only permissions: ruff, pytest, the phone check over `git ls-files`, and gitleaks over the full history. The gitleaks pre-commit hook scans staged changes only, so CI must run its own full scan. Pin every version.
- [ ] **Step 6: Write the README.** What it is, status "early development, nothing to run yet", a link to the design, and the data credit line.
- [ ] **Step 7: Prove the hook works.** Stage a temporary file containing a phone number and run `pre-commit run`. Expected: the phone check fails. Delete the file.
- [ ] **Step 8: Commit** with the message `Add project foundations and private-data check`.

### Task 2: Import the register

**Files:**
- Create: `backend/src/leasing_desk/rents/importer.py`, `backend/src/leasing_desk/rents/reference/ejari_property_sub_type.csv`, `backend/src/leasing_desk/rents/reference/NOTICE`
- Test: `backend/tests/rents/conftest.py`, `backend/tests/rents/test_importer.py`

**Interfaces:**
- Produces:

```python
@dataclass(frozen=True)
class ImportReport:
    rows_read: int
    rows_kept: int
    dropped: dict[str, int]      # reason -> rows; first matching reason only
    newest_start: date | None    # newest start date not after loaded_on
    loaded_on: date | None       # newest load_timestamp

class SourceFormatError(ValueError): ...

def import_rents(sources: list[Path], out: Path, *, since: date) -> ImportReport
```

- Parquet columns: `record_id` (`"{contract_id}-{line_number}"`), `start_date`, `annual_aed`, `bedrooms`, `home_type` (`flat` or `villa`), `size_sqm` (null when 0 or empty), `project`, `community`, `area`.
- `make_csv(path, rows)` in `conftest.py` writes all 41 source columns from defaults plus overrides, gzipped when the name ends `.gz`.

Drop reasons, checked in this order:

| Reason | Keep only |
|---|---|
| `not_residential` | `property_usage_en` is Residential |
| `not_flat_or_villa` | `ejari_property_type_id` is 842 (Flat), 903 (Studio) or 841 (Villa) |
| `renewal` | `contract_reg_type_id` is 1. Renewals follow rent caps, so they are not market asking levels |
| `several_properties` | `no_of_prop` is 1 |
| `bedrooms_unknown` | Sub-type has a bedroom count in the code list, or the type is Studio (0) |
| `not_about_a_year` | 330 to 400 days from start to end |
| `amount_out_of_range` | `annual_amount` from 10,000 to 5,000,000 |
| `too_old` | Start date on or after `since` |
| `duplicate` | First row for each `record_id` |

- [ ] **Step 1: Write the failing tests.**
  - `test_keeps_a_normal_contract`: one default row gives `rows_kept == 1` and the exact nine output values.
  - `test_drops_with_reason`: parametrised, one overridden row per reason above, asserting `dropped == {reason: 1}`. Include a labour camp row (type 4) and a 30-day contract.
  - `test_counts_add_up`: `rows_read == rows_kept + sum(dropped.values())`.
  - `test_reads_split_gzip_parts_with_arabic_and_quoted_commas`: two `.csv.gz` parts give both rows, with the project name `"Tower A, Phase 1"` intact.
  - `test_missing_column_names_it_and_keeps_previous_output`: raises `SourceFormatError` containing `annual_amount`, and an existing output file is byte-for-byte unchanged.
  - `test_future_start_is_not_newest`: a 2205 start date does not set `newest_start`.
  - `test_zero_size_becomes_null`.
- [ ] **Step 2: Run them.** `uv run pytest tests/rents/test_importer.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement `import_rents`.** Read every column as text with DuckDB `read_csv`, then convert, so one bad value cannot stop the import. Trim names. Write to a temporary file beside `out`, then replace it. Copy the code list and its credit lines from `taza-ae/dubai-property-codes`.
- [ ] **Step 4: Run them.** Expected: PASS.
- [ ] **Step 5: Commit** with the message `Import registered rent contracts`.

### Task 3: Resolve place names

**Files:**
- Create: `backend/src/leasing_desk/rents/places.py`, `reference/areas.csv`, `reference/master-communities.csv`, `reference/variants.csv`, `reference/aliases.csv`
- Modify: `reference/NOTICE`
- Test: `backend/tests/rents/test_places.py`

**Interfaces:**
- Produces:

```python
@dataclass(frozen=True)
class Place:
    slug: str
    kind: Literal["community", "area"]
    name: str                        # for display
    register_names: tuple[str, ...]  # exact values in the Parquet community or area column

def resolve_place(text: str) -> Place | None
```

- [ ] **Step 1: Write the failing tests.**

```python
@pytest.mark.parametrize("text,kind,slug", [
    ("JLT", "community", "dmcc-master-community"),
    ("jumeirah lake towers", "community", "dmcc-master-community"),
    ("Dubai Marina", "community", "dubai-marina"),
    ("دبي مارينا", "community", "dubai-marina"),
    ("Marsa Dubai", "area", "marsa-dubai"),
    ("JBR", "community", "jumeriah-beach-residence-jbr"),
    ("JVC", "community", "jumeirah-village-circle"),
    ("downtown", "community", "downtown-dubai"),
    ("International City", "community", "international-city-phase-1"),
    ("Dubai Silicon Oasis", "community", "silicon-oasis"),
    ("  business   bay ", "community", "business-bay"),
    ("Al Barsha 1", "area", "al-barsha-first"),
])
def test_resolves(text, kind, slug): ...

@pytest.mark.parametrize("text", ["", "Al Barsha", "Marinaa", "Abu Dhabi", "near metro"])
def test_returns_none_instead_of_guessing(text): ...
```

  Also `test_every_alias_points_to_a_known_place`, and `test_display_name_is_the_market_name`: JLT displays as "Jumeirah Lake Towers (JLT)", not "DMCC Master Community".
- [ ] **Step 2: Run them.** Expected: FAIL.
- [ ] **Step 3: Implement `resolve_place`.** Exact match on a normalised key (lowercase, spaces and punctuation removed, Arabic letter forms unified as in the `match_key` column). Try aliases first, then communities, then areas. No fuzzy matching here: typo handling is measured separately in plan 4. A place with no rent contracts in the lists (for example "Al Barsha") is not resolvable. `aliases.csv` has `alias,kind,slug,display_name`.
- [ ] **Step 4: Run them.** Expected: PASS.
- [ ] **Step 5: Commit** with the message `Resolve market place names to register names`.

### Task 4: Compare rents

**Files:**
- Create: `backend/src/leasing_desk/rents/compare.py`
- Test: `backend/tests/rents/test_compare.py`

**Interfaces:**
- Consumes: the Parquet columns from Task 2, and `Place` from Task 3.
- Produces:

```python
@dataclass(frozen=True)
class RentQuery:
    place: Place
    bedrooms: int
    home_type: Literal["flat", "villa"]
    as_of: date
    project: str | None = None
    size_sqm: float | None = None

@dataclass(frozen=True)
class RentComparison:
    status: Literal["ok", "too_few"]
    level: Literal["project", "place"] | None   # None when too_few
    count: int                                  # records found at the widest level tried
    median_aed: int | None
    p25_aed: int | None
    p75_aed: int | None
    earliest_start: date | None
    latest_start: date | None
    record_ids: tuple[str, ...]                 # every record used, newest first
    source: str

MIN_RECORDS = 10
WINDOW_DAYS = 365
SIZE_TOLERANCE = 0.20

def compare_rents(store: Path, query: RentQuery) -> RentComparison
```

Rules: use contracts starting after `as_of - 365 days` and up to `as_of`. Try the project first when one is given, then the place. With a size, use only records within 20% of it at both levels. A level needs 10 records. Project names match exactly after normalising. When `too_few`, every figure is None and `record_ids` is empty.

- [ ] **Step 1: Write the failing tests.**
  - `test_median_and_quartiles`: rents 100,000 to 110,000 in steps of 1,000 (11 records) give 105,000, 102,500 and 107,500.
  - `test_nine_records_is_too_few` and `test_ten_records_is_enough`.
  - `test_prefers_project_then_falls_back_to_place`: 10 project records give `project`; 9 give `place`.
  - `test_old_data_gives_too_few`: 50 records, all 13 months before `as_of`.
  - `test_future_contracts_are_excluded`.
  - `test_unknown_size_never_counts_as_a_match`: 20 records without a size, queried with `size_sqm=80`, give `too_few`.
  - `test_never_mixes_bedrooms_home_types_or_places`.
  - `test_record_ids_match_count_and_are_newest_first`.
- [ ] **Step 2: Run them.** Expected: FAIL.
- [ ] **Step 3: Implement `compare_rents`** using parameterised DuckDB queries, never text pasted into SQL. Round amounts to whole dirhams.
- [ ] **Step 4: Run them.** Expected: PASS.
- [ ] **Step 5: Commit** with the message `Compare rents against registered contracts`.

### Task 5: Commands, and the go or no-go report on the real file

**Files:**
- Create: `backend/src/leasing_desk/cli.py`, `backend/src/leasing_desk/rents/report.py`, `docs/data/rent-records.md`
- Test: `backend/tests/rents/test_report.py`, `backend/tests/test_cli.py`

**Interfaces:**
- Consumes: `import_rents`, `resolve_place`, `compare_rents`.
- Produces:

```python
@dataclass(frozen=True)
class DataReport:
    passed: bool
    reasons: tuple[str, ...]       # why it failed; empty when passed
    coverage: float                # share of the 24 cells with status "ok"
    cells: tuple[tuple[str, int, int, int | None], ...]   # place, bedrooms, count, median
    project_named_share: float
    newest_start: date | None

def build_report(store: Path, imported: ImportReport) -> DataReport
def to_markdown(report: DataReport, imported: ImportReport) -> str
```

- Commands: `leasing-desk rents import SOURCES... --out data/rents.parquet --since YYYY-MM-DD` also writes `data/rents.import.json`. `leasing-desk rents report --store data/rents.parquet --out docs/data/rent-records.md` exits 1 when the report fails.

The 24 cells are 1 and 2 bedroom flats in: Dubai Marina, JLT, JVC, Downtown Dubai, Business Bay, JBR, Palm Jumeirah, The Greens, Dubai Silicon Oasis, International City, Al Barsha First, Al Nahda Second.

**Pass:** newest start date within 45 days of `loaded_on`, and at least 20 of the 24 cells have enough records. `as_of` is `loaded_on`.

- [ ] **Step 1: Write the failing tests.** `test_passes_at_twenty_cells`, `test_fails_at_nineteen_cells_and_says_why`, `test_fails_when_newest_contract_is_46_days_old`, `test_markdown_has_counts_drop_reasons_and_source_credit`, `test_cli_missing_file_gives_one_line_error_and_exit_2`.
- [ ] **Step 2: Run them.** Expected: FAIL.
- [ ] **Step 3: Implement** `report.py` and `cli.py` (argparse).
- [ ] **Step 4: Run the whole suite.** `uv run pytest && uv run ruff check .`. Expected: all pass.
- [ ] **Step 5: Commit** with the message `Add rent data commands and quality report`.
- [ ] **Step 6: Run on the real file.** Needs a person to download Rent Contracts from the portal. Save the licence PDF's version and link in the report. Look at 10 kept and 10 dropped rows by hand, and check the facts listed at the top of this plan.
- [ ] **Step 7: Decide.** If it passes, commit `docs/data/rent-records.md` (counts and medians only, no records) and go to plan 2. If it fails, stop and bring the report back, because the price comparison then has to be redesigned.

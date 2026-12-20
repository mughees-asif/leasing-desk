from datetime import date, timedelta

import pytest

from leasing_desk.rents.compare import SOURCE
from leasing_desk.rents.importer import import_rents
from leasing_desk.rents.places import resolve_place
from leasing_desk.rents.report import PLACE_NAMES, build_report, to_markdown

LOADED = date(2026, 12, 19)
CELLS = [(name, bedrooms) for name in PLACE_NAMES for bedrooms in (1, 2)]


def rows_for(cells, *, newest=date(2026, 12, 1)):
    """Ten made-up contracts for each place and bedroom count."""
    rows = []
    for name, bedrooms in cells:
        place = resolve_place(name)
        column = "master_project_en" if place.kind == "community" else "area_name_en"
        for i in range(10):
            start = newest - timedelta(days=i)
            rows.append(
                {
                    "contract_id": f"{place.slug}-{bedrooms}-{i}",
                    "contract_start_date": str(start),
                    "contract_end_date": str(start + timedelta(days=364)),
                    "ejari_property_sub_type_id": str(bedrooms),
                    "project_name_en": "Tower A" if i < 5 else "",
                    "master_project_en": "",
                    "area_name_en": "",
                    column: place.register_names[0],
                }
            )
    return rows


@pytest.fixture
def report(tmp_path, make_csv):
    def _report(rows):
        store = tmp_path / "rents.parquet"
        imported = import_rents([make_csv(tmp_path / "r.csv", rows)], store, since=date(2025, 1, 1))
        assert imported.loaded_on == LOADED
        return build_report(store, imported), imported

    return _report


def test_checks_twelve_places_that_all_resolve():
    assert len(PLACE_NAMES) == 12
    assert all(resolve_place(name) for name in PLACE_NAMES)


def test_passes_at_twenty_cells(report):
    result, _ = report(rows_for(CELLS[:20]))
    assert result.passed
    assert result.reasons == ()
    assert result.coverage == pytest.approx(20 / 24)
    assert len(result.cells) == 24
    assert result.cells[0] == ("Dubai Marina", 1, "ok", 90, 10, 120_000)
    assert result.cells[-1][2:] == ("too_few", None, 0, None)
    assert result.project_named_share == 0.5


def test_fails_at_nineteen_cells_and_says_why(report):
    result, _ = report(rows_for(CELLS[:19]))
    assert not result.passed
    assert result.reasons == ("Only 19 of 24 place and size checks have enough records; need 20.",)


def test_newest_contract_may_be_45_days_old(report):
    result, _ = report(rows_for(CELLS, newest=LOADED - timedelta(days=45)))
    assert result.passed


def test_fails_when_newest_contract_is_46_days_old(report):
    result, _ = report(rows_for(CELLS, newest=LOADED - timedelta(days=46)))
    assert not result.passed
    assert result.reasons == ("The newest contract is 46 days older than the file; limit is 45.",)


def test_old_contracts_are_called_out_of_date_not_too_few(report):
    result, imported = report(rows_for(CELLS, newest=LOADED - timedelta(days=112)))
    assert result.reasons == ("The newest contract is 112 days older than the file; limit is 45.",)
    text = to_markdown(result, imported)
    assert "| Dubai Marina | 1 | - | 10 | out of date |" in text
    assert "too few" not in text


def test_only_future_contracts_fails_without_crashing(report):
    future = {"contract_start_date": "2027-03-01", "contract_end_date": "2028-02-28"}
    result, imported = report([future])
    assert result.reasons == ("No contract had started when the file was published.",)
    assert "Fail" in to_markdown(result, imported)


def test_markdown_has_counts_drop_reasons_and_source_credit(report):
    result, imported = report(rows_for(CELLS) + [{"contract_id": "Z", "no_of_prop": "2"}])
    text = to_markdown(result, imported)
    assert "**Result: Pass**" in text
    assert "| Rows read | 241 |" in text
    assert "| several_properties | 1 |" in text
    assert "| Jumeirah Lake Towers (JLT) | 1 | 90 | 10 | 120,000 |" in text
    assert SOURCE in text
    assert "dubai-marina-1-0" not in text  # no individual records

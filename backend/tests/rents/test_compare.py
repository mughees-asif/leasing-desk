from datetime import date, timedelta

import pytest

from leasing_desk.rents.compare import SOURCE, RentQuery, compare_rents
from leasing_desk.rents.importer import import_rents
from leasing_desk.rents.places import resolve_place

AS_OF = date(2026, 12, 20)
MARINA = resolve_place("Dubai Marina")


def contracts(count, *, start=date(2026, 10, 1), rent=100_000, prefix="C", **fields):
    """Made-up contracts, each starting a day later and costing 1,000 more than the last."""
    return [
        {
            "contract_id": f"{prefix}{i}",
            "contract_start_date": str(start + timedelta(days=i)),
            "contract_end_date": str(start + timedelta(days=i + 364)),
            "annual_amount": str(rent + 1_000 * i),
        }
        | fields
        for i in range(count)
    ]


@pytest.fixture
def compare(tmp_path, make_csv):
    def _compare(rows, **query):
        store = tmp_path / "rents.parquet"
        import_rents([make_csv(tmp_path / "rents.csv", rows)], store, since=date(2020, 1, 1))
        defaults = {"place": MARINA, "bedrooms": 2, "home_type": "flat", "as_of": AS_OF}
        return compare_rents(store, RentQuery(**defaults | query))

    return _compare


def assert_no_figures(result):
    assert (result.level, result.window_days) == (None, None)
    assert (result.median_aed, result.p25_aed, result.p75_aed) == (None, None, None)
    assert (result.earliest_start, result.latest_start, result.record_ids) == (None, None, ())


def test_median_and_quartiles(compare):
    result = compare(contracts(11))
    assert result.status == "ok"
    assert result.level == "place"
    assert result.count == 11
    assert (result.p25_aed, result.median_aed, result.p75_aed) == (102_500, 105_000, 107_500)
    assert (result.earliest_start, result.latest_start) == (date(2026, 10, 1), date(2026, 10, 11))


def test_carries_the_source_credit(compare):
    assert compare(contracts(10)).source == SOURCE
    assert SOURCE == (
        "Source: Dubai Land Department, Rent Contracts, Open Data Licence,"
        " https://data.dubai/en/l/468586"
    )


def test_nine_records_is_too_few(compare):
    result = compare(contracts(9))
    assert result.status == "too_few"
    assert result.count == 9
    assert_no_figures(result)


def test_ten_records_is_enough(compare):
    assert compare(contracts(10)).status == "ok"


def test_prefers_the_project(compare):
    rows = contracts(10, project_name_en="Tower A") + contracts(
        30, prefix="D", rent=300_000, project_name_en="Tower B"
    )
    result = compare(rows, project="tower  a")
    assert (result.level, result.count, result.median_aed) == ("project", 10, 104_500)


def test_falls_back_to_the_place_when_the_project_has_nine(compare):
    rows = contracts(9, project_name_en="Tower A") + contracts(
        30, prefix="D", project_name_en="Tower B"
    )
    result = compare(rows, project="Tower A")
    assert (result.level, result.count) == ("place", 39)


@pytest.mark.parametrize("project", ["", "-"])
def test_blank_project_does_not_match_contracts_without_one(compare, project):
    rows = contracts(12, project_name_en="") + contracts(12, prefix="D", project_name_en="Tower B")
    result = compare(rows, project=project)
    assert (result.level, result.count) == ("place", 24)


RECENT, OLDER = date(2026, 10, 1), date(2026, 3, 1)


def test_uses_the_last_90_days_when_there_are_enough(compare):
    rows = contracts(10, start=RECENT, rent=80_000) + contracts(
        40, start=OLDER, rent=200_000, prefix="OLD"
    )
    result = compare(rows)
    assert (result.window_days, result.count, result.median_aed) == (90, 10, 84_500)


def test_window_starts_after_the_ninetieth_day_back(compare):
    edge = AS_OF - timedelta(days=90)
    inside = contracts(10, start=edge + timedelta(days=1))
    on_edge = contracts(1, start=edge, prefix="EDGE")
    assert compare(inside + on_edge).count == 10


def test_recent_rents_nearby_beat_old_rents_in_the_same_project(compare):
    rows = contracts(20, start=OLDER, project_name_en="Tower A") + contracts(
        10, start=RECENT, prefix="D", project_name_en="Tower B"
    )
    result = compare(rows, project="Tower A")
    assert (result.level, result.window_days, result.count) == ("place", 90, 10)


def test_falls_back_to_a_year_in_the_same_project_first(compare):
    rows = contracts(20, start=OLDER, project_name_en="Tower A") + contracts(
        9, start=RECENT, prefix="D", project_name_en="Tower B"
    )
    result = compare(rows, project="Tower A")
    assert (result.level, result.window_days, result.count) == ("project", 365, 20)
    assert compare(rows).count == 29


def test_contracts_from_over_a_year_ago_are_excluded(compare):
    old = contracts(50, start=date(2025, 10, 1), prefix="OLD")
    result = compare(old + contracts(3))
    assert (result.status, result.count) == ("too_few", 3)


def test_window_edges(compare):
    edge = AS_OF - timedelta(days=365)
    rows = [
        contracts(1, start=edge, prefix="A")[0],
        contracts(1, start=edge + timedelta(days=1), prefix="B")[0],
        contracts(1, start=AS_OF, prefix="C")[0],
        contracts(1, start=AS_OF + timedelta(days=1), prefix="D")[0],
    ]
    assert compare(rows).count == 2


def test_old_download_gives_no_comparison(compare):
    """Enough records in the window, but nothing recent anywhere in the file."""
    result = compare(contracts(50, start=date(2026, 3, 1)), as_of=date(2026, 12, 20))
    assert result.status == "out_of_date"
    assert_no_figures(result)


def test_contracts_registered_ahead_do_not_make_an_old_download_look_fresh(compare):
    published = {"load_timestamp": "2026-06-01T10:00:00.000Z"}
    ahead = contracts(1, start=date(2026, 11, 1), prefix="X", master_project_en="Business Bay")
    rows = [row | published for row in contracts(50, start=date(2026, 4, 1)) + ahead]
    assert compare(rows).status == "out_of_date"
    assert compare(rows, as_of=date(2026, 6, 2)).status == "ok"


def test_quiet_place_is_fine_when_the_download_is_recent(compare):
    recent_elsewhere = contracts(
        1, start=date(2026, 12, 10), prefix="X", master_project_en="Business Bay"
    )
    result = compare(contracts(20, start=date(2026, 3, 1)) + recent_elsewhere)
    assert (result.status, result.count) == ("ok", 20)


def test_size_keeps_records_within_twenty_percent(compare):
    rows = (
        contracts(5, prefix="A", actual_area="80")
        + contracts(5, prefix="B", actual_area="120")
        + contracts(5, prefix="C", actual_area="79.9")
        + contracts(5, prefix="D", actual_area="120.1")
    )
    assert compare(rows, size_sqm=100).count == 10


def test_unknown_size_never_counts_as_a_match(compare):
    result = compare(contracts(20, actual_area="0"), size_sqm=80)
    assert (result.status, result.count) == ("too_few", 0)


@pytest.mark.parametrize(
    "fields",
    [
        {"ejari_property_sub_type_id": "1"},
        {"ejari_property_type_id": "841"},
        {"master_project_en": "Business Bay"},
        {"master_project_en": ""},
    ],
)
def test_never_mixes_bedrooms_home_types_or_places(compare, fields):
    result = compare(contracts(12) + contracts(12, prefix="D", rent=900_000, **fields))
    assert result.count == 12


def test_area_places_search_the_area_column(compare):
    rows = contracts(12, master_project_en="", area_name_en="Al Barsha First")
    result = compare(rows, place=resolve_place("Al Barsha 1"))
    assert (result.status, result.count) == ("ok", 12)


def test_record_ids_match_count_and_are_newest_first(compare):
    result = compare(contracts(11))
    assert result.record_ids == tuple(f"C{i}-1" for i in range(10, -1, -1))


@pytest.mark.parametrize("query", [{"size_sqm": 0}, {"size_sqm": -5}, {"bedrooms": -1}])
def test_rejects_impossible_queries(compare, query):
    with pytest.raises(ValueError, match=next(iter(query))):
        compare(contracts(10), **query)

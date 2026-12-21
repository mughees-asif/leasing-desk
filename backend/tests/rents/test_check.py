from dataclasses import replace
from datetime import date, timedelta

import pytest

from leasing_desk.listings import Listing
from leasing_desk.rents.check import check_rent
from leasing_desk.rents.importer import import_rents
from leasing_desk.rents.places import resolve_place

AS_OF = date(2026, 12, 20)
HOME = Listing(
    ref="A",
    title="Flat",
    place=resolve_place("Dubai Marina"),
    project=None,
    bedrooms=2,
    home_type="flat",
    rent_aed=105_000,
    size_sqm=None,
    max_cheques=None,
    pets=None,
    furnished=None,
    metro_walk_minutes=None,
    available_from=None,
)


@pytest.fixture
def store(tmp_path, make_csv):
    """Eleven contracts from 100,000 to 110,000, so the usual range is 102,500 to 107,500."""
    rows = [
        {
            "contract_id": f"C{i}",
            "contract_start_date": str(date(2026, 11, 1) + timedelta(days=i)),
            "contract_end_date": str(date(2027, 10, 31) + timedelta(days=i)),
            "annual_amount": str(100_000 + 1_000 * i),
        }
        for i in range(11)
    ]
    path = tmp_path / "rents.parquet"
    import_rents([make_csv(tmp_path / "r.csv", rows)], path, since=date(2025, 1, 1))
    return path


@pytest.mark.parametrize(
    "rent,position",
    [
        (102_499, "below"),
        (102_500, "within"),
        (107_500, "within"),
        (107_501, "above"),
    ],
)
def test_position_against_the_usual_range(store, rent, position):
    check = check_rent(replace(HOME, rent_aed=rent), store, AS_OF)
    assert (check.position, check.unavailable) == (position, None)
    assert check.comparison.count == 11


def test_too_few_similar_contracts(store):
    check = check_rent(replace(HOME, bedrooms=5), store, AS_OF)
    assert (check.position, check.unavailable) == (None, "too_few")


def test_old_data(store):
    check = check_rent(HOME, store, date(2027, 6, 1))
    assert (check.position, check.unavailable) == (None, "out_of_date")


@pytest.mark.parametrize("missing", [None, "nowhere.parquet"])
def test_no_data_file_is_not_an_error(tmp_path, missing):
    check = check_rent(HOME, missing and tmp_path / missing, AS_OF)
    assert (check.position, check.unavailable, check.comparison) == (None, "no_data", None)


def test_size_and_project_are_used(store):
    assert check_rent(replace(HOME, size_sqm=95), store, AS_OF).position == "within"
    assert check_rent(replace(HOME, size_sqm=300), store, AS_OF).unavailable == "too_few"
    by_project = check_rent(replace(HOME, project="Example Tower"), store, AS_OF)
    assert by_project.comparison.level == "project"

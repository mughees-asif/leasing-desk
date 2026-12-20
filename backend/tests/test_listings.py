import csv
from datetime import date
from pathlib import Path

import pytest

from leasing_desk.listings import ListingError, load_listings

DEMO = Path(__file__).parent.parent / "demo"
MAPPING = DEMO / "mapping.toml"
ROW = {
    "Reference": "PP-1",
    "Headline": "Bright flat",
    "Community": "JLT",
    "Building": "Copper Reed",
    "Beds": "2",
    "Type": "Apartment",
    "Size (sq ft)": "1,000",
    "Annual Rent": "AED 95,000",
    "Max Cheques": "4",
    "Pets": "Allowed",
    "Furnished": "Unfurnished",
    "Walk to Metro (min)": "7",
    "Available From": "15/01/2027",
}


def write(path, rows):
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return path


@pytest.fixture
def load(tmp_path):
    return lambda *rows: load_listings(
        write(tmp_path / "listings.csv", [ROW | row for row in rows]), MAPPING
    )


def test_loads_a_full_row(load):
    [listing] = load({})
    assert (listing.ref, listing.title, listing.project) == ("PP-1", "Bright flat", "Copper Reed")
    assert listing.place.slug == "dmcc-master-community"
    assert (listing.bedrooms, listing.home_type, listing.rent_aed) == (2, "flat", 95_000)
    assert listing.size_sqm == pytest.approx(92.9, abs=0.01)
    assert (listing.max_cheques, listing.metro_walk_minutes) == (4, 7)
    assert (listing.pets, listing.furnished) == (True, False)
    assert listing.available_from == date(2027, 1, 15)


def test_blank_details_are_unknown_not_no(load):
    blank = ("Building", "Size (sq ft)", "Max Cheques", "Pets", "Furnished")
    [listing] = load(dict.fromkeys((*blank, "Walk to Metro (min)", "Available From"), " "))
    assert listing.pets is None
    assert listing.furnished is None
    assert listing.project is None
    assert listing.size_sqm is None
    assert listing.max_cheques is None
    assert listing.metro_walk_minutes is None
    assert listing.available_from is None


def test_studio_has_no_bedrooms(load):
    assert load({"Beds": "Studio"})[0].bedrooms == 0


def test_townhouse_is_a_villa(load):
    assert load({"Type": "Townhouse"})[0].home_type == "villa"


@pytest.mark.parametrize(
    "column,value,reason",
    [
        ("Reference", "", "Reference"),
        ("Community", "Marinaa", "Marinaa"),
        ("Beds", "two", "Beds"),
        ("Beds", "-1", "Beds"),
        ("Type", "Castle", "Castle"),
        ("Annual Rent", "", "Annual Rent"),
        ("Annual Rent", "call us", "Annual Rent"),
        ("Annual Rent", "9,500", "per year"),  # probably a monthly figure
        ("Size (sq ft)", "0", "Size"),
        ("Max Cheques", "0", "Max Cheques"),
        ("Pets", "maybe", "maybe"),
        ("Available From", "2027-01-15", "Available From"),
    ],
)
def test_bad_values_say_which_row_and_why(load, column, value, reason):
    with pytest.raises(ListingError, match=rf"Row 2: .*{reason}"):
        load({column: value})


def test_reports_every_bad_row_at_once(load):
    with pytest.raises(ListingError) as error:
        load({"Beds": "x"}, {"Reference": "PP-2"}, {"Reference": "PP-3", "Type": "Boat"})
    assert "Row 2:" in str(error.value)
    assert "Row 3:" not in str(error.value)
    assert "Row 4:" in str(error.value)


def test_repeated_reference_is_an_error(load):
    with pytest.raises(ListingError, match="Row 3: .*PP-1"):
        load({}, {})


def test_missing_column_is_named(tmp_path):
    row = {name: value for name, value in ROW.items() if name != "Beds"}
    with pytest.raises(ListingError, match="Beds"):
        load_listings(write(tmp_path / "l.csv", [row]), MAPPING)


def test_another_brokerage_needs_only_another_mapping(tmp_path, load):
    mapping = tmp_path / "other.toml"
    mapping.write_text(
        """
[columns]
ref = "id"
title = "name"
place = "area"
project = "tower"
bedrooms = "br"
home_type = "kind"
size = "sqm"
rent = "price"
max_cheques = "chq"
pets = "animals"
furnished = "furn"
metro_walk_minutes = "metro"
available_from = "from"

[values]
size_unit = "sqm"
date = "%Y-%m-%d"
studio = ["st"]
flat = ["apt"]
villa = ["villa"]
yes = ["y"]
no = ["n"]
"""
    )
    values = ["PP-1", "Bright flat", "JLT", "Copper Reed", "2", "apt", "92.903", "95000"]
    values += ["4", "y", "n", "7", "2027-01-15"]
    names = ["id", "name", "area", "tower", "br", "kind", "sqm", "price"]
    names += ["chq", "animals", "furn", "metro", "from"]
    other = write(tmp_path / "other.csv", [dict(zip(names, values, strict=True))])
    assert load_listings(other, mapping) == load({})


def test_demo_listings_load():
    listings = load_listings(DEMO / "listings.csv", MAPPING)
    assert len(listings) == 40
    assert sum(listing.place.slug == "dubai-marina" for listing in listings) == 12
    assert sum(listing.pets is None for listing in listings) >= 8

import csv

import pytest

from leasing_desk.rents.places import ALIASES, PLACES, resolve_place


@pytest.mark.parametrize(
    "text,kind,slug",
    [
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
        ("Dubai Hills", "community", "dubai-hills-estate"),
        ("Damac Hills 2", "community", "damac-hills-2"),
        ("Al Barsha 1", "area", "al-barsha-first"),
        ("al barsha first", "area", "al-barsha-first"),
        ("أبو هيل", "area", "abu-hail"),
        ("ابو هيل", "area", "abu-hail"),
    ],
)
def test_resolves(text, kind, slug):
    place = resolve_place(text)
    assert (place.kind, place.slug) == (kind, slug)


@pytest.mark.parametrize(
    "text",
    ["", "  ", "1", "Al Barsha", "Marinaa", "Abu Dhabi", "near metro", "Deira", "Dubai Marina 2"],
)
def test_returns_none_instead_of_guessing(text):
    assert resolve_place(text) is None


def test_displays_the_market_name_and_searches_the_register_name():
    place = resolve_place("JLT")
    assert place.name == "Jumeirah Lake Towers (JLT)"
    assert place.register_names == ("DMCC Master Community",)


def test_display_name_is_the_same_however_the_place_was_found():
    assert resolve_place("DMCC Master Community").name == resolve_place("JLT").name


def test_every_alias_points_to_a_known_place_with_one_display_name():
    places = {(r["kind"], r["slug"]) for r in csv.DictReader(PLACES.open(encoding="utf-8"))}
    names = {}
    for row in csv.DictReader(ALIASES.open(encoding="utf-8")):
        key = (row["kind"], row["slug"])
        assert key in places
        assert names.setdefault(key, row["display_name"]) == row["display_name"]


def test_register_names_resolve_to_themselves():
    """An alias must not redirect a name that the register already uses."""
    redirected = set()
    for row in csv.DictReader(PLACES.open(encoding="utf-8")):
        if row["kind"] == "community" and resolve_place(row["name_en"]).slug != row["slug"]:
            redirected.add(row["name_en"])
    # 53 contracts use this name; nearly all of Dubai Hills is under "Dubai Hills Estate".
    assert redirected == {"DUBAI HILLS"}

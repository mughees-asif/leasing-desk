import random
from dataclasses import replace
from datetime import date
from pathlib import Path

import pytest

from leasing_desk.enquiry import Need, Reading
from leasing_desk.listings import Listing, load_listings
from leasing_desk.matching import build_shortlist
from leasing_desk.rents.places import resolve_place

DEMO = Path(__file__).parent.parent / "demo"
HOME = Listing(
    ref="A",
    title="Flat",
    place=resolve_place("JLT"),
    project=None,
    bedrooms=2,
    home_type="flat",
    rent_aed=120_000,
    size_sqm=100,
    max_cheques=4,
    pets=True,
    furnished=False,
    metro_walk_minutes=10,
    available_from=date(2027, 1, 15),
)


def need(kind, number=None, text=None, strength="firm", quote="words"):
    return Need(kind=kind, strength=strength, quote=quote, number=number, period="none", text=text)


def shortlist(needs, homes, unclear=()):
    return build_shortlist(Reading("en", tuple(needs), tuple(unclear)), homes)


def outcome(one_need, **home):
    """met, missed or confirm for one flexible need, so that the home is never removed."""
    [match] = shortlist(
        [one_need.model_copy(update={"strength": "flexible"})], [replace(HOME, **home)]
    ).matches
    return match.checks[0].result


@pytest.mark.parametrize(
    "one_need,met,missed",
    [
        (need("budget", 120_000), {"rent_aed": 120_000}, {"rent_aed": 120_001}),
        (need("bedrooms", 2), {"bedrooms": 2}, {"bedrooms": 3}),
        (need("home_type", text="flat"), {"home_type": "flat"}, {"home_type": "villa"}),
        (need("place", text="jlt"), {}, {"place": resolve_place("JVC")}),
        (need("cheques", 4), {"max_cheques": 4}, {"max_cheques": 3}),
        (need("pets", text="yes"), {"pets": True}, {"pets": False}),
        (need("furnished", text="yes"), {"furnished": True}, {"furnished": False}),
        (need("furnished", text="no"), {"furnished": False}, {"furnished": True}),
        (need("metro"), {"metro_walk_minutes": 10}, {"metro_walk_minutes": 11}),
        (
            need("move_in", text="2027-01-15"),
            {"available_from": date(2027, 1, 15)},
            {"available_from": date(2027, 1, 16)},
        ),
    ],
)
def test_met_and_missed(one_need, met, missed):
    assert outcome(one_need, **met) == "met"
    assert outcome(one_need, **missed) == "missed"


@pytest.mark.parametrize(
    "one_need,field",
    [
        (need("cheques", 4), "max_cheques"),
        (need("pets", text="yes"), "pets"),
        (need("furnished", text="yes"), "furnished"),
        (need("metro"), "metro_walk_minutes"),
        (need("move_in", text="2027-01-15"), "available_from"),
    ],
)
def test_unknown_details_stay_and_need_confirming(one_need, field):
    result = shortlist([one_need], [replace(HOME, **{field: None})])
    assert result.matches[0].checks[0].result == "confirm"


def test_no_pets_needs_no_check():
    result = shortlist([need("pets", text="no")], [replace(HOME, pets=False)])
    assert result.matches[0].checks == ()


def test_missed_firm_need_removes_and_missed_flexible_need_stays():
    assert shortlist([need("bedrooms", 3)], [HOME]).matches == ()
    kept = shortlist([need("bedrooms", 3, strength="flexible")], [HOME]).matches
    assert kept[0].checks[0].result == "missed"


def test_several_needs_of_a_kind_mean_any_will_do():
    homes = [replace(HOME, ref=name, place=resolve_place(name)) for name in ("JLT", "JVC", "JBR")]
    result = shortlist([need("place", text="JLT"), need("place", text="JVC")], homes)
    assert {match.listing.ref for match in result.matches} == {"JLT", "JVC"}
    assert all(len(match.checks) == 1 for match in result.matches)


def test_a_flexible_budget_does_not_show_homes_far_above_it():
    budget = need("budget", 100_000, strength="flexible")
    homes = [
        replace(HOME, ref="near", rent_aed=120_000),
        replace(HOME, ref="far", rent_aed=120_001),
    ]
    result = shortlist([budget], homes)
    assert [match.listing.ref for match in result.matches] == ["near"]
    assert result.removed_by == {"budget": 1}


def test_unknown_place_is_reported_and_does_not_filter():
    result = shortlist([need("place", text="Marinaa", quote="in Marinaa")], [HOME], ["13 chqs"])
    assert result.not_understood == ("13 chqs", "in Marinaa")
    assert len(result.matches) == 1
    assert result.matches[0].checks == ()


def test_known_place_still_filters_when_another_is_unknown():
    needs = [need("place", text="JVC"), need("place", text="Marinaa", quote="Marinaa")]
    result = shortlist(needs, [HOME])
    assert result.matches == ()
    assert result.not_understood == ("Marinaa",)


def test_no_match_says_what_removed_homes():
    homes = [HOME, replace(HOME, ref="B", bedrooms=3), replace(HOME, ref="C", rent_aed=90_000)]
    result = shortlist([need("bedrooms", 1), need("budget", 100_000)], homes)
    assert result.matches == ()
    assert result.considered == 3
    assert result.removed_by == {"bedrooms": 3, "budget": 2}


def test_order_is_misses_then_confirms_then_rent_then_reference():
    homes = [
        replace(HOME, ref="miss", furnished=False, rent_aed=50_000),
        replace(HOME, ref="confirm", furnished=True, pets=None, rent_aed=60_000),
        replace(HOME, ref="dear", furnished=True, rent_aed=130_000),
        replace(HOME, ref="b", furnished=True, rent_aed=110_000),
        replace(HOME, ref="a", furnished=True, rent_aed=110_000),
    ]
    needs = [need("furnished", text="yes", strength="flexible"), need("pets", text="yes")]
    refs = [match.listing.ref for match in shortlist(needs, homes).matches]
    assert refs == ["a", "b", "dear", "confirm", "miss"]


def test_at_most_five():
    homes = [replace(HOME, ref=str(i)) for i in range(9)]
    result = shortlist([], homes)
    assert (len(result.matches), result.fitting, result.considered) == (5, 9, 9)


def test_details_explain_the_result():
    result = shortlist([need("budget", 130_000), need("cheques", 2)], [HOME])
    assert [check.detail for check in result.matches[0].checks] == [
        "AED 120,000 a year; budget is 130,000",
        "Up to 4 cheques; asked for 2",
    ]


def breaks(home, one_need):
    """Written separately from the matcher, as a check on it."""
    match one_need.kind:
        case "budget":
            return home.rent_aed > one_need.number
        case "bedrooms":
            return home.bedrooms != one_need.number
        case "place":
            return home.place != resolve_place(one_need.text)
        case "cheques":
            return home.max_cheques is not None and home.max_cheques < one_need.number
        case "pets":
            return home.pets is False
        case "furnished":
            return home.furnished is (one_need.text == "no")
        case "metro":
            return home.metro_walk_minutes is not None and home.metro_walk_minutes > 10


def test_no_returned_match_misses_a_firm_need():
    homes = load_listings(DEMO / "listings.csv", DEMO / "mapping.toml")
    pick, shown = random.Random(7), 0
    for _ in range(2_000):
        options = [
            need("budget", pick.randrange(50_000, 220_000, 5_000)),
            need("bedrooms", pick.randrange(4)),
            need("place", text=pick.choice(["JLT", "JVC", "Dubai Marina", "Business Bay"])),
            need("cheques", pick.choice([1, 2, 4, 6])),
            need("pets", text="yes"),
            need("furnished", text=pick.choice(["yes", "no"])),
            need("metro"),
        ]
        needs = pick.sample(options, pick.randrange(1, 5))
        for match in shortlist(needs, homes).matches:
            shown += 1
            assert not any(breaks(match.listing, one_need) for one_need in needs)
    assert shown > 1_000


def test_a_place_that_could_not_be_used_is_reported_as_not_applied():
    result = shortlist([need("place", text="Marinaa", quote="Marinaa")], [HOME])
    assert result.not_applied == ("place",)


def test_a_place_is_applied_when_one_of_them_was_understood():
    needs = [need("place", text="JLT"), need("place", text="Marinaa", quote="Marinaa")]
    assert shortlist(needs, [HOME]).not_applied == ()


def test_unclear_words_are_not_applied():
    reading = Reading("en", (), ("10k",), ("budget",))
    assert build_shortlist(reading, [HOME]).not_applied == ("budget",)

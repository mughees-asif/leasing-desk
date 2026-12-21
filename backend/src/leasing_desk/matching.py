"""Check every listing against a client's needs.

Plain code, so a home that breaks a firm need can never be shown as a match, whatever the enquiry
or Claude says.
"""

from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date
from typing import Literal

from .enquiry import BASICS, Need, Reading
from .listings import Listing
from .rents.places import Place, resolve_place

Result = Literal["met", "missed", "confirm"]

MAX_MATCHES = 5
NEAR_METRO_MINUTES = 10
# "Around 120k" does not mean 180k.
FLEXIBLE_BUDGET_LIMIT = 1.20


@dataclass(frozen=True)
class Check:
    kind: str
    result: Result
    strength: Literal["firm", "flexible"]
    detail: str


@dataclass(frozen=True)
class Match:
    listing: Listing
    checks: tuple[Check, ...]


@dataclass(frozen=True)
class Shortlist:
    matches: tuple[Match, ...]  # the best few
    fitting: int  # all the homes that fit
    considered: int
    removed_by: dict[str, int]  # need kind -> homes it ruled out; one home can count for several
    not_understood: tuple[str, ...]  # the client's words that could not be used
    not_applied: tuple[str, ...] = ()  # needs the client stated that could not filter homes


def build_shortlist(reading: Reading, listings: list[Listing]) -> Shortlist:
    places: dict[str, Place] = {}
    not_understood = list(reading.unclear)
    needs: dict[str, list[Need]] = defaultdict(list)
    for need in reading.needs:
        if need.kind == "pets" and need.text == "no":
            continue  # any home suits a client without a pet
        if need.kind == "place":
            place = resolve_place(need.text or "")
            if place is None:
                not_understood.append(need.quote)
                continue
            places[need.text] = place
        needs[need.kind].append(need)

    stated = {need.kind for need in reading.needs} | set(reading.unclear_kinds)
    unused = stated - set(needs) - {"pets"}
    order = [*BASICS, "home_type", "cheques", "pets", "furnished", "metro"]
    not_applied = tuple(kind for kind in order if kind in unused)

    matches, removed_by = [], Counter()
    for listing in listings:
        checks = tuple(_check(listing, wanted, places) for wanted in needs.values())
        broken = {
            check.kind
            for check in checks
            if check.result == "missed" and _rules_out(check, listing, needs)
        }
        if broken:
            removed_by.update(broken)
        else:
            matches.append(Match(listing, checks))

    matches.sort(key=_order)
    return Shortlist(
        matches=tuple(matches[:MAX_MATCHES]),
        fitting=len(matches),
        considered=len(listings),
        removed_by=dict(removed_by),
        not_understood=tuple(dict.fromkeys(not_understood)),
        not_applied=not_applied,
    )


def _rules_out(check: Check, listing: Listing, needs: dict[str, list[Need]]) -> bool:
    if check.strength == "firm":
        return True
    if check.kind != "budget":
        return False
    return listing.rent_aed > max(need.number for need in needs["budget"]) * FLEXIBLE_BUDGET_LIMIT


def _order(match: Match) -> tuple:
    results = Counter(check.result for check in match.checks)
    return results["missed"], results["confirm"], match.listing.rent_aed, match.listing.ref


def _check(listing: Listing, needs: list[Need], places: dict[str, Place]) -> Check:
    """Several needs of one kind, such as two places, are met when any of them is."""
    results = {_result(listing, need, places) for need in needs}
    result = next(r for r in ("met", "confirm", "missed") if r in results)
    strength = "firm" if any(need.strength == "firm" for need in needs) else "flexible"
    return Check(needs[0].kind, result, strength, _detail(listing, needs, places))


def _result(listing: Listing, need: Need, places: dict[str, Place]) -> Result:
    number = need.number or 0
    match need.kind:
        case "budget":
            met = listing.rent_aed <= number
        case "bedrooms":
            met = listing.bedrooms == number
        case "home_type":
            met = listing.home_type == need.text
        case "place":
            met = listing.place == places[need.text]
        case "cheques":
            met = None if listing.max_cheques is None else listing.max_cheques >= number
        case "pets":
            met = listing.pets
        case "furnished":
            met = None if listing.furnished is None else listing.furnished == (need.text == "yes")
        case "metro":
            walk = listing.metro_walk_minutes
            met = None if walk is None else walk <= NEAR_METRO_MINUTES
        case "move_in":
            ready = listing.available_from
            met = None if ready is None else ready <= date.fromisoformat(need.text)
    return "confirm" if met is None else "met" if met else "missed"


def _detail(listing: Listing, needs: list[Need], places: dict[str, Place]) -> str:
    """A short note for the broker: what the home has, then what was asked for."""
    asked = " or ".join(dict.fromkeys(_asked(need, places) for need in needs))
    match needs[0].kind:
        case "budget":
            return f"AED {listing.rent_aed:,} a year; budget is {asked}"
        case "bedrooms":
            return f"{bedrooms(listing.bedrooms)}; asked for {asked}"
        case "home_type":
            return f"{listing.home_type.capitalize()}; asked for {asked}"
        case "place":
            return f"{listing.place.name}; asked for {asked}"
        case "cheques":
            most = listing.max_cheques
            has = "Cheques not listed" if most is None else f"Up to {most} cheque{'s' * (most > 1)}"
            return f"{has}; asked for {asked}"
        case "pets":
            return {True: "Pets allowed", False: "No pets", None: "Pet rules not listed"}[
                listing.pets
            ]
        case "furnished":
            has = {True: "Furnished", False: "Unfurnished", None: "Furnishing not listed"}
            return f"{has[listing.furnished]}; asked for {asked}"
        case "metro":
            walk = listing.metro_walk_minutes
            return "Metro walk not listed" if walk is None else f"{walk} minutes' walk to the metro"
        case "move_in":
            ready = listing.available_from
            has = "Move-in date not listed" if ready is None else f"Available {_day(ready)}"
            return f"{has}; needed by {asked}"


def _asked(need: Need, places: dict[str, Place]) -> str:
    match need.kind:
        case "budget":
            return f"{need.number:,.0f}"
        case "bedrooms":
            return bedrooms(int(need.number))
        case "cheques":
            return f"{need.number:.0f}"
        case "place":
            return places[need.text].name
        case "furnished":
            return "furnished" if need.text == "yes" else "unfurnished"
        case "move_in":
            return _day(date.fromisoformat(need.text))
        case _:
            return need.text or ""


def bedrooms(count: int) -> str:
    return "Studio" if count == 0 else f"{count} bedroom{'s' * (count > 1)}"


def _day(day: date) -> str:
    return f"{day.day} {day:%B %Y}"

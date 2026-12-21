"""Say whether a listing's price is below, within or above what similar homes rent for."""

from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Literal

from ..listings import Listing
from .compare import RentComparison, RentQuery, compare_rents


@dataclass(frozen=True)
class RentCheck:
    """Either `position` or `unavailable` is set, never both."""

    position: Literal["below", "within", "above"] | None
    unavailable: Literal["no_data", "too_few", "out_of_date"] | None
    comparison: RentComparison | None


def check_rent(listing: Listing, store: Path | None, as_of: date) -> RentCheck:
    """The usual range is the middle half of similar contracts, including both ends."""
    if store is None or not store.exists():
        return RentCheck(None, "no_data", None)
    comparison = compare_rents(
        store,
        RentQuery(
            place=listing.place,
            bedrooms=listing.bedrooms,
            home_type=listing.home_type,
            as_of=as_of,
            project=listing.project,
            size_sqm=listing.size_sqm,
        ),
    )
    if comparison.status != "ok":
        return RentCheck(None, comparison.status, comparison)
    if listing.rent_aed < comparison.p25_aed:
        position = "below"
    elif listing.rent_aed > comparison.p75_aed:
        position = "above"
    else:
        position = "within"
    return RentCheck(position, None, comparison)

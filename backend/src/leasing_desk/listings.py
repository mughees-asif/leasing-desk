"""Load a brokerage's listing export, using a mapping file to say what its columns mean."""

import csv
import re
import tomllib
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Literal

from .rents.places import Place, resolve_place

SQM_PER_SQFT = 0.092903
YEARLY_RENT = range(10_000, 5_000_001)


@dataclass(frozen=True)
class Listing:
    """None means the listing does not say, which is different from "no"."""

    ref: str
    title: str
    place: Place
    project: str | None
    bedrooms: int  # 0 is a studio
    home_type: Literal["flat", "villa"]
    rent_aed: int  # per year
    size_sqm: float | None
    max_cheques: int | None
    pets: bool | None
    furnished: bool | None
    metro_walk_minutes: int | None
    available_from: date | None


class ListingError(ValueError):
    """The export cannot be used. The message lists every problem found."""


def load_listings(csv_path: Path, mapping_path: Path) -> list[Listing]:
    mapping = tomllib.loads(mapping_path.read_text(encoding="utf-8"))
    with csv_path.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        missing = set(mapping["columns"].values()) - set(reader.fieldnames or ())
        if missing:
            raise ListingError(f"{csv_path.name} has no column: {', '.join(sorted(missing))}")
        rows = list(reader)

    listings, problems, seen = [], [], set()
    for number, row in enumerate(rows, start=2):  # row 1 is the header
        try:
            listing = _Row(row, mapping).listing()
            if listing.ref in seen:
                raise ValueError(f"reference {listing.ref} is used more than once")
        except ValueError as error:
            problems.append(f"Row {number}: {error}")
        else:
            seen.add(listing.ref)
            listings.append(listing)
    if problems:
        raise ListingError("\n".join(problems))
    return listings


class _Row:
    def __init__(self, row: dict[str, str], mapping: dict) -> None:
        self.row, self.columns, self.values = row, mapping["columns"], mapping["values"]

    def listing(self) -> Listing:
        return Listing(
            ref=self.required("ref", str),
            title=self.required("title", str),
            place=self.required("place", self.place),
            project=self.optional("project", str),
            bedrooms=self.required("bedrooms", self.bedrooms),
            home_type=self.required("home_type", self.home_type),
            rent_aed=self.required("rent", self.rent),
            size_sqm=self.optional("size", self.size),
            max_cheques=self.optional("max_cheques", self.cheques),
            pets=self.optional("pets", self.yes_or_no),
            furnished=self.optional("furnished", self.yes_or_no),
            metro_walk_minutes=self.optional("metro_walk_minutes", self.whole_number),
            available_from=self.optional("available_from", self.date),
        )

    def optional[T](self, field: str, convert: Callable[[str], T]) -> T | None:
        text = (self.row[self.columns[field]] or "").strip()
        if not text:
            return None
        try:
            return convert(text)
        except ValueError as error:
            raise ValueError(f'{self.columns[field]} "{text}" {error}') from None

    def required[T](self, field: str, convert: Callable[[str], T]) -> T:
        value = self.optional(field, convert)
        if value is None:
            raise ValueError(f"{self.columns[field]} is empty")
        return value

    def place(self, text: str) -> Place:
        if place := resolve_place(text):
            return place
        raise ValueError("is not a place we recognise")

    def bedrooms(self, text: str) -> int:
        return 0 if text.casefold() in self.values["studio"] else self.whole_number(text)

    def home_type(self, text: str) -> Literal["flat", "villa"]:
        for home_type in ("flat", "villa"):
            if text.casefold() in self.values[home_type]:
                return home_type
        raise ValueError("is not in the mapping file")

    def rent(self, text: str) -> int:
        rent = round(_number(re.sub(r"(?i)aed", "", text)))
        if rent not in YEARLY_RENT:
            raise ValueError("does not look like a rent per year")
        return rent

    def size(self, text: str) -> float:
        size = _number(text)
        if size <= 0:
            raise ValueError("must be more than zero")
        return (
            round(size * SQM_PER_SQFT, 1) if self.values["size_unit"] == "sqft" else round(size, 1)
        )

    def cheques(self, text: str) -> int:
        cheques = self.whole_number(text)
        if not 1 <= cheques <= 12:
            raise ValueError("must be from 1 to 12")
        return cheques

    def yes_or_no(self, text: str) -> bool:
        if text.casefold() in self.values["yes"]:
            return True
        if text.casefold() in self.values["no"]:
            return False
        raise ValueError("is not in the mapping file")

    def whole_number(self, text: str) -> int:
        if not re.fullmatch(r"[0-9]+", text):
            raise ValueError("is not a whole number")
        return int(text)

    def date(self, text: str) -> date:
        try:
            return datetime.strptime(text, self.values["date"]).date()
        except ValueError:
            raise ValueError(f"does not match the date format {self.values['date']}") from None


def _number(text: str) -> float:
    cleaned = re.sub(r"[\s,]", "", text)
    if not re.fullmatch(r"[0-9]+(\.[0-9]+)?", cleaned):
        raise ValueError("is not a number")
    return float(cleaned)

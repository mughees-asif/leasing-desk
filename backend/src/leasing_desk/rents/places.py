"""Translate the place names people use into the names the rent register uses.

Matching is exact after tidying up spelling, so an unknown or ambiguous name gives no answer rather
than a nearby guess.
"""

import csv
import re
import unicodedata
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Literal

REFERENCE = Path(__file__).parent / "reference"
PLACES = REFERENCE / "places.csv"
ALIASES = REFERENCE / "aliases.csv"

ARABIC_FORMS = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ة": "ه"})
ORDINALS = ("first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth", "ninth")


@dataclass(frozen=True)
class Place:
    slug: str
    kind: Literal["community", "area"]
    name: str
    register_names: tuple[str, ...]


def resolve_place(text: str) -> Place | None:
    """Return the place, or None when the name is unknown or could mean several places."""
    index = _index()
    key = normalise(text)
    if place := index.get(key):
        return place
    # "Al Barsha 1" is "Al Barsha First" in the register.
    if match := re.fullmatch(r"(.+?)([1-9])", key):
        return index.get(match[1] + ORDINALS[int(match[2]) - 1])
    return None


def normalise(text: str) -> str:
    """Lowercase, with only letters and digits, and Arabic letter forms unified."""
    text = unicodedata.normalize("NFKC", text).casefold().translate(ARABIC_FORMS)
    return "".join(char for char in text if char.isalnum())


@cache
def _index() -> dict[str, Place]:
    aliases = _rows(ALIASES)
    display = {(row["kind"], row["slug"]): row["display_name"] for row in aliases}

    places: dict[tuple[str, str], Place] = {}
    names: dict[str, dict[str, set[Place]]] = {"community": {}, "area": {}}
    for row in _rows(PLACES):
        key = (row["kind"], row["slug"])
        name = row["name_en"]
        places[key] = Place(row["slug"], row["kind"], display.get(key, name), (name,))
        for spelling in filter(None, (name, row["name_ar"])):
            names[row["kind"]].setdefault(normalise(spelling), set()).add(places[key])

    # Later entries win: an everyday name beats a community, which beats an area.
    index: dict[str, Place] = {}
    for kind in ("area", "community"):
        for spelling, matches in names[kind].items():
            if len(matches) == 1:
                index[spelling] = next(iter(matches))
    for row in aliases:
        index[normalise(row["alias"])] = places[row["kind"], row["slug"]]
    return index


def _rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))

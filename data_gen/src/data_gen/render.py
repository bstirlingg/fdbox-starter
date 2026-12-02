"""Canonical and messy renderings of a person's name, phone and address.

The four address lines are always distinct, so a stored value classifies as exactly one style.
Every premise has a unit number so `2/14` and `Unit 2, 14` can both be observed.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

NAME_STYLES: tuple[str, ...] = ("canonical", "surname_first", "initial", "typo")
PHONE_STYLES: tuple[str, ...] = ("e164", "national", "landline", "missing")
ADDRESS_STYLES: tuple[str, ...] = ("canonical", "abbreviated", "unit_slash", "stale")

STREET_ABBREV: dict[str, str] = {
    "Street": "St",
    "Road": "Rd",
    "Avenue": "Ave",
    "Drive": "Dr",
    "Parade": "Pde",
    "Place": "Pl",
    "Crescent": "Cres",
    "Court": "Ct",
    "Lane": "Ln",
}


class AddressSource(Protocol):
    unit: int
    street_number: int
    street_name: str
    street_type: str
    suburb: str
    postcode: str
    prev_street_number: int
    prev_street_name: str
    prev_street_type: str
    prev_suburb: str
    prev_postcode: str


@dataclass(frozen=True)
class RenderedAddress:
    line: str
    street: str
    suburb: str
    postcode: str


def typo_given(given: str) -> str:
    chars = list(given)
    if len(chars) >= 2 and chars[0] != chars[1]:
        chars[0], chars[1] = chars[1], chars[0]
        return "".join(chars)
    return f"{given}h"


def render_name(given: str, family: str, style: str) -> str:
    if style == "canonical":
        return f"{given} {family}"
    if style == "surname_first":
        return f"{family.upper()}, {given.upper()}"
    if style == "initial":
        return f"{given[0]}. {family}"
    if style == "typo":
        return f"{typo_given(given)} {family}"
    raise ValueError(f"unknown name style {style}")


def render_phone(digits: str, style: str) -> str | None:
    if len(digits) != 8 or not digits.isdigit():
        raise ValueError(f"mobile digits must be 8 numbers, got {digits!r}")
    if style == "missing":
        return None
    if style == "e164":
        return f"+614{digits}"
    if style == "national":
        return f"04{digits[0:2]} {digits[2:5]} {digits[5:8]}"
    if style == "landline":
        return f"(02) {digits[0:4]} {digits[4:8]}"
    raise ValueError(f"unknown phone style {style}")


def _line(street: str, suburb: str, postcode: str) -> str:
    return f"{street}, {suburb} NSW {postcode}"


def _current_street(source: AddressSource, street_type: str) -> str:
    return f"Unit {source.unit}, {source.street_number} {source.street_name} {street_type}"


def render_address(source: AddressSource, style: str) -> RenderedAddress:
    if style == "canonical":
        street = _current_street(source, source.street_type)
        return RenderedAddress(
            line=_line(street, source.suburb, source.postcode),
            street=street,
            suburb=source.suburb,
            postcode=source.postcode,
        )
    if style == "abbreviated":
        street = _current_street(source, STREET_ABBREV[source.street_type])
        return RenderedAddress(
            line=_line(street, source.suburb, source.postcode),
            street=street,
            suburb=source.suburb,
            postcode=source.postcode,
        )
    if style == "unit_slash":
        short = STREET_ABBREV[source.street_type]
        street = f"{source.unit}/{source.street_number} {source.street_name} {short}"
        return RenderedAddress(
            line=_line(street, source.suburb, source.postcode),
            street=street,
            suburb=source.suburb,
            postcode=source.postcode,
        )
    if style == "stale":
        street = (
            f"Unit {source.unit}, {source.prev_street_number} "
            f"{source.prev_street_name} {source.prev_street_type}"
        )
        return RenderedAddress(
            line=_line(street, source.prev_suburb, source.prev_postcode),
            street=street,
            suburb=source.prev_suburb,
            postcode=source.prev_postcode,
        )
    raise ValueError(f"unknown address style {style}")


def classify_name(name: str, given: str, family: str) -> str:
    matches = [style for style in NAME_STYLES if render_name(given, family, style) == name]
    if len(matches) != 1:
        raise ValueError(f"name {name!r} matched {matches}")
    return matches[0]


def classify_phone(value: str | None) -> str:
    if value is None:
        return "missing"
    if value.startswith("+614") and len(value) == 12 and value[4:].isdigit():
        return "e164"
    parts = value.split(" ")
    if len(parts) == 3 and parts[0].startswith("04") and len(parts[0]) == 4:
        return "national"
    if value.startswith("(02) ") and len(parts) == 3:
        return "landline"
    raise ValueError(f"unrecognised phone {value!r}")


def classify_address(source: AddressSource, line: str) -> str:
    matches = [style for style in ADDRESS_STYLES if render_address(source, style).line == line]
    if len(matches) != 1:
        raise ValueError(f"address {line!r} matched {matches}")
    return matches[0]


def classify_email(stored: str | None, personal: str) -> str:
    if stored is None:
        return "missing"
    if stored == personal:
        return "own"
    return "shared"

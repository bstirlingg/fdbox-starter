"""Name, phone and address styles stay distinct and match the brief's examples."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from data_gen.render import (
    ADDRESS_STYLES,
    PHONE_STYLES,
    STREET_ABBREV,
    classify_phone,
    render_address,
    render_name,
    render_phone,
)


def test_name_styles_match_the_brief_examples() -> None:
    assert render_name("Jonathan", "Smith", "canonical") == "Jonathan Smith"
    assert render_name("Jonathan", "Smith", "surname_first") == "SMITH, JONATHAN"
    assert render_name("Jonathan", "Smith", "initial") == "J. Smith"
    assert render_name("Jonathan", "Smith", "typo") == "oJnathan Smith"


def test_phone_styles_round_trip() -> None:
    digits = "12345678"
    assert render_phone(digits, "e164") == "+61412345678"
    assert render_phone(digits, "national") == "0412 345 678"
    assert render_phone(digits, "landline") == "(02) 1234 5678"
    assert render_phone(digits, "missing") is None
    for style in PHONE_STYLES:
        assert classify_phone(render_phone(digits, style)) == style


@pytest.mark.parametrize("street_type", STREET_ABBREV)
def test_address_styles_are_unique(street_type: str) -> None:
    source = SimpleNamespace(
        unit=2,
        street_number=14,
        street_name="Harris",
        street_type=street_type,
        suburb="Marrickville",
        postcode="2204",
        prev_street_number=15,
        prev_street_name="Harris Old",
        prev_street_type="Road" if street_type != "Road" else "Street",
        prev_suburb="Marrickville West",
        prev_postcode="2205",
    )
    lines = [render_address(source, style).line for style in ADDRESS_STYLES]
    assert len(set(lines)) == len(ADDRESS_STYLES)


def test_address_styles_match_the_brief_examples() -> None:
    source = SimpleNamespace(
        unit=2,
        street_number=14,
        street_name="Harris",
        street_type="Street",
        suburb="Marrickville",
        postcode="2204",
        prev_street_number=9,
        prev_street_name="George",
        prev_street_type="Road",
        prev_suburb="Newtown",
        prev_postcode="2042",
    )
    assert (
        render_address(source, "canonical").line
        == "Unit 2, 14 Harris Street, Marrickville NSW 2204"
    )
    abbreviated = render_address(source, "abbreviated").line
    assert abbreviated == "Unit 2, 14 Harris St, Marrickville NSW 2204"
    assert render_address(source, "unit_slash").line == "2/14 Harris St, Marrickville NSW 2204"
    assert render_address(source, "stale").line == "Unit 2, 9 George Road, Newtown NSW 2042"

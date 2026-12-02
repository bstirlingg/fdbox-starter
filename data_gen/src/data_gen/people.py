"""Ground-truth people. Flags are assigned by exact counts so rates do not flake."""

from __future__ import annotations

import random
import unicodedata

from faker import Faker

from data_gen.config import Config
from data_gen.models import Person
from data_gen.render import STREET_ABBREV
from data_gen.rng import assign_count

STREET_TYPES: tuple[str, ...] = tuple(STREET_ABBREV)


def generate_people(cfg: Config, rng: random.Random) -> list[Person]:
    fake = Faker("en_AU")
    fake.random = rng
    people: list[Person] = []
    for index in range(1, cfg.population.people + 1):
        given = _clean_name(fake.first_name())
        family = _clean_name(fake.last_name())
        suburb = _clean_place(fake.city())
        prev_suburb = _clean_place(fake.city())
        if prev_suburb == suburb:
            prev_suburb = f"{suburb} West"
        street_name, street_type = _street(fake, rng)
        prev_name, prev_type = _street(fake, rng)
        if prev_name == street_name:
            prev_name = f"{street_name} Old"
        if prev_type == street_type:
            current = STREET_TYPES.index(street_type)
            prev_type = STREET_TYPES[(current + 1) % len(STREET_TYPES)]
        number = rng.randint(1, 200)
        prev_number = number + 1 if number < 200 else number - 1
        postcode_n = rng.randint(2000, 2234)
        prev_postcode_n = postcode_n - 1 if postcode_n == 2234 else postcode_n + 1
        people.append(
            Person(
                true_person_id=f"P{index:06d}",
                given_name=given,
                family_name=family,
                email=_email(given, family, index),
                mobile_digits=f"{rng.randrange(100_000_000):08d}",
                unit=rng.randint(1, 12),
                street_number=number,
                street_name=street_name,
                street_type=street_type,
                suburb=suburb,
                postcode=str(postcode_n),
                prev_street_number=prev_number,
                prev_street_name=prev_name,
                prev_street_type=prev_type,
                prev_suburb=prev_suburb,
                prev_postcode=str(prev_postcode_n),
                concession=False,
                hardship=False,
                has_solar=False,
                moved=False,
                origin="gullwing",
            )
        )
    _assign_flags(people, cfg, rng)
    return people


def _assign_flags(people: list[Person], cfg: Config, rng: random.Random) -> None:
    ids = [person.true_person_id for person in people]
    by_id = {person.true_person_id: person for person in people}
    population = cfg.population
    for pid in assign_count(ids, population.brolga_rate, rng):
        by_id[pid].origin = "brolga"
    for pid in assign_count(ids, population.concession_rate, rng):
        by_id[pid].concession = True
    for pid in assign_count(ids, population.hardship_rate, rng):
        by_id[pid].hardship = True
    for pid in assign_count(ids, population.solar_rate, rng):
        by_id[pid].has_solar = True
    for pid in assign_count(ids, population.moved_rate, rng):
        by_id[pid].moved = True


def _street(fake: Faker, rng: random.Random) -> tuple[str, str]:
    return _clean_name(fake.last_name()), STREET_TYPES[rng.randrange(len(STREET_TYPES))]


def _clean_name(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value)
    kept = "".join(ch for ch in normalized if ch.isascii() and (ch.isalpha() or ch in " -'"))
    return " ".join(kept.split()) or "Alex"


def _clean_place(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value)
    kept = "".join(ch for ch in normalized if ch.isascii() and (ch.isalnum() or ch in " -'"))
    return " ".join(kept.split()) or "Sydney"


def _email(given: str, family: str, index: int) -> str:
    return f"{_slug(given)}.{_slug(family)}.{index}@example.test"


def _slug(value: str) -> str:
    return "".join(ch for ch in value.lower() if ch.isascii() and ch.isalpha()) or "name"

"""CRM rows derived from the ground-truth population, before messiness is applied."""

from __future__ import annotations

import random
from datetime import date, timedelta

from data_gen.config import Config
from data_gen.models import CrmRow, Person
from data_gen.render import render_address, render_name, render_phone
from data_gen.rng import assign_count


def derive_crm(people: list[Person], cfg: Config, rng: random.Random) -> list[CrmRow]:
    ids = [person.true_person_id for person in people]
    duplicate_ids = assign_count(ids, cfg.population.multi_crm_rate, rng)
    other_brand = set(duplicate_ids[: len(duplicate_ids) // 2])
    by_id = {person.true_person_id: person for person in people}
    rows: list[CrmRow] = []
    counters = {"gullwing": 1, "brolga": 1}

    def add(person: Person, source: str) -> None:
        crm_id = _next_id(counters, source)
        person.crm_ids.append(crm_id)
        if not person.primary_crm_id:
            person.primary_crm_id = crm_id
        rows.append(
            CrmRow(
                crm_id=crm_id,
                true_person_id=person.true_person_id,
                full_name=render_name(person.given_name, person.family_name, "canonical"),
                email=person.email,
                phone=render_phone(person.mobile_digits, "e164"),
                address=render_address(person, "canonical").line,
                concession_flag=1 if person.concession else 0,
                hardship_flag=(1 if person.hardship else 0) if source == "brolga" else None,
                source_crm=source,
                created_at=_created_at(rng, source),
            )
        )

    for person in people:
        add(person, person.origin)
    for pid in duplicate_ids:
        person = by_id[pid]
        if pid in other_brand:
            source = "brolga" if person.origin == "gullwing" else "gullwing"
        else:
            source = person.origin
        add(person, source)
    return rows


def _next_id(counters: dict[str, int], source: str) -> str:
    number = counters[source]
    counters[source] = number + 1
    if source == "gullwing":
        return f"GW-{number:06d}"
    if source == "brolga":
        return f"BRL{number:05d}"
    raise ValueError(source)


def _created_at(rng: random.Random, source: str) -> str:
    # Brolga records pre-date the 2023 acquisition. Gullwing records span the merger.
    if source == "brolga":
        start, end = date(2014, 1, 1), date(2023, 3, 1)
    else:
        start, end = date(2016, 1, 1), date(2025, 6, 1)
    return (start + timedelta(days=rng.randrange((end - start).days))).isoformat()

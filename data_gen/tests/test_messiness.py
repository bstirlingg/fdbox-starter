"""Measured messiness stays within ±2 percentage points of config.yaml."""

from __future__ import annotations

from collections import Counter
from pathlib import Path

from data_gen.config import Config
from data_gen.models import GroundTruth, PersonTruth
from data_gen.render import classify_address, classify_email, classify_name, classify_phone
from data_gen.tests.conftest import query

TOLERANCE = 0.02


def test_multi_crm_rate(ground_truth: GroundTruth, config: Config) -> None:
    counts = Counter(link.true_person_id for link in ground_truth.crm_records)
    multi = sum(1 for count in counts.values() if count >= 2)
    _close(multi, len(ground_truth.people), config.population.multi_crm_rate)
    assert all(count <= 2 for count in counts.values())


def test_crm_contact_rates(world_dir: Path, ground_truth: GroundTruth, config: Config) -> None:
    people = {person.true_person_id: person for person in ground_truth.people}
    links = {link.source_id: link.true_person_id for link in ground_truth.crm_records}
    rows = query(world_dir / "crm.db", "SELECT * FROM customers")
    assert len(rows) == len(links)
    names: Counter[str] = Counter()
    phones: Counter[str] = Counter()
    addresses: Counter[str] = Counter()
    emails: Counter[str] = Counter()
    for row in rows:
        person = people[links[row["crm_id"]]]
        names[classify_name(row["full_name"], person.given_name, person.family_name)] += 1
        phones[classify_phone(row["phone"])] += 1
        addresses[classify_address(person, row["address"])] += 1
        emails[classify_email(row["email"], person.email)] += 1
    _weights(names, config.messiness.name.as_dict())
    _weights(phones, config.messiness.phone.as_dict())
    _weights(addresses, config.messiness.address.as_dict())
    _weights(emails, config.messiness.email_weights())
    shared = [row["email"] for row in rows if str(row["email"] or "").startswith("household.")]
    assert shared
    assert all(count >= 2 for count in Counter(shared).values())


def test_billing_contact_and_ext_ref_rates(
    world_dir: Path,
    ground_truth: GroundTruth,
    config: Config,
) -> None:
    people = {person.true_person_id: person for person in ground_truth.people}
    partners = {
        link.source_id: people[link.true_person_id] for link in ground_truth.business_partners
    }
    crm_ids = {link.source_id for link in ground_truth.crm_records}
    names: Counter[str] = Counter()
    phones: Counter[str] = Counter()
    addresses: Counter[str] = Counter()
    for row in query(world_dir / "billing.db", "SELECT * FROM business_partners"):
        person = partners[row["GPART"]]
        names[classify_name(row["NAME1"], person.given_name, person.family_name)] += 1
        phones[classify_phone(row["TELF1"])] += 1
    for row in query(world_dir / "billing.db", "SELECT * FROM installations"):
        person = next(item for item in people.values() if item.anlage == row["ANLAGE"])
        addresses[classify_address(person, row["PREMISE_ADDR"])] += 1
    _weights(names, config.messiness.name.as_dict())
    _weights(phones, config.messiness.phone.as_dict())
    _weights(addresses, config.messiness.address.as_dict())

    bad = 0
    accounts = query(world_dir / "billing.db", "SELECT * FROM contract_accounts")
    for row in accounts:
        person = next(item for item in people.values() if item.vkont == row["VKONT"])
        ext_ref = row["EXT_REF"]
        if ext_ref is not None and ext_ref not in crm_ids:
            raise AssertionError(f"EXT_REF {ext_ref} is not a CRM id")
        if ext_ref is None or ext_ref not in person.crm_ids:
            bad += 1
    _close(bad, len(accounts), config.messiness.ext_ref_bad_rate)


def test_ticket_requester_and_account_quote_rates(
    world_dir: Path,
    ground_truth: GroundTruth,
    config: Config,
) -> None:
    people = {person.true_person_id: person for person in ground_truth.people}
    labels = {label.ticket_id: label for label in ground_truth.tickets}
    styles: Counter[str] = Counter()
    quoted = 0
    rows = query(world_dir / "tickets.db", "SELECT * FROM tickets")
    for row in rows:
        person: PersonTruth = people[labels[row["id"]].true_person_id]
        email, phone = row["requester_email"], row["requester_phone"]
        if email and phone:
            styles["both"] += 1
        elif email:
            styles["email_only"] += 1
        elif phone:
            styles["phone_only"] += 1
        else:
            raise AssertionError(f"ticket {row['id']} has no requester contact")
        if person.vkont in row["body"]:
            quoted += 1
    _weights(styles, config.messiness.requester.as_dict())
    _close(quoted, len(rows), config.messiness.quote_account_rate)


def _weights(counts: Counter[str], weights: dict[str, float]) -> None:
    total = sum(counts.values())
    assert set(counts) == {key for key, weight in weights.items() if weight > 0}
    for key, weight in weights.items():
        _close(counts[key], total, weight)


def _close(count: int, total: int, rate: float) -> None:
    assert total > 0
    assert abs(count / total - rate) <= TOLERANCE + 1e-9

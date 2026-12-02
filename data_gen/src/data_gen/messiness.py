"""Messiness applied after clean records exist. Rates come from config and are allocated exactly."""

from __future__ import annotations

import random

from data_gen.config import Config
from data_gen.models import BillingData, CrmRow, Person, TicketRow
from data_gen.render import render_address, render_name, render_phone
from data_gen.resolutions import HARDSHIP_PHRASES
from data_gen.rng import assign_count, assign_labels


def apply_messiness(
    crm_rows: list[CrmRow],
    billing: BillingData,
    tickets: list[TicketRow],
    people: list[Person],
    cfg: Config,
    rng: random.Random,
) -> None:
    by_id = {person.true_person_id: person for person in people}
    _mess_crm(crm_rows, by_id, cfg, rng)
    _mess_billing(billing, by_id, cfg, rng)
    _mess_ext_ref(billing, people, by_id, cfg, rng)
    _mess_tickets(tickets, by_id, cfg, rng)


def _mess_crm(
    rows: list[CrmRow],
    by_id: dict[str, Person],
    cfg: Config,
    rng: random.Random,
) -> None:
    keys = [row.crm_id for row in rows]
    names = assign_labels(keys, cfg.messiness.name.as_dict(), rng)
    phones = assign_labels(keys, cfg.messiness.phone.as_dict(), rng)
    addresses = assign_labels(keys, cfg.messiness.address.as_dict(), rng)
    emails = assign_labels(keys, cfg.messiness.email_weights(), rng)
    for row in rows:
        person = by_id[row.true_person_id]
        row.full_name = render_name(person.given_name, person.family_name, names[row.crm_id])
        row.phone = render_phone(person.mobile_digits, phones[row.crm_id])
        row.address = render_address(person, addresses[row.crm_id]).line
        style = emails[row.crm_id]
        if style == "missing":
            row.email = None
        elif style == "own":
            row.email = person.email
        elif style == "shared":
            row.email = None
        else:
            raise ValueError(style)
    shared = [row for row in rows if emails[row.crm_id] == "shared"]
    shared.sort(key=lambda row: row.crm_id)
    for index, row in enumerate(shared):
        pair = index // 2
        if len(shared) % 2 == 1 and index == len(shared) - 1:
            pair = (index - 1) // 2
        row.email = f"household.{pair}@example.test"


def _mess_billing(
    billing: BillingData,
    by_id: dict[str, Person],
    cfg: Config,
    rng: random.Random,
) -> None:
    keys = [row.gpart for row in billing.partners]
    names = assign_labels(keys, cfg.messiness.name.as_dict(), rng)
    phones = assign_labels(keys, cfg.messiness.phone.as_dict(), rng)
    addresses = assign_labels(keys, cfg.messiness.address.as_dict(), rng)
    premises = {row.true_person_id: row for row in billing.installations}
    for partner in billing.partners:
        person = by_id[partner.true_person_id]
        partner.name = render_name(person.given_name, person.family_name, names[partner.gpart])
        partner.phone = render_phone(person.mobile_digits, phones[partner.gpart])
        rendered = render_address(person, addresses[partner.gpart])
        partner.street = rendered.street
        partner.suburb = rendered.suburb
        partner.postcode = rendered.postcode
        premises[partner.true_person_id].premise_addr = rendered.line


def _mess_ext_ref(
    billing: BillingData,
    people: list[Person],
    by_id: dict[str, Person],
    cfg: Config,
    rng: random.Random,
) -> None:
    keys = [account.vkont for account in billing.accounts]
    bad = sorted(assign_count(keys, cfg.messiness.ext_ref_bad_rate, rng))
    missing = set(bad[: len(bad) // 2])
    stale = set(bad[len(bad) // 2 :])
    index_of = {person.true_person_id: index for index, person in enumerate(people)}
    for account in billing.accounts:
        if account.vkont in missing:
            account.ext_ref = None
            continue
        if account.vkont not in stale:
            continue
        person = by_id[account.true_person_id]
        neighbor = people[(index_of[person.true_person_id] + 1) % len(people)]
        if neighbor.primary_crm_id in person.crm_ids:
            raise RuntimeError("stale EXT_REF pointed at the same person")
        account.ext_ref = neighbor.primary_crm_id


def _mess_tickets(
    tickets: list[TicketRow],
    by_id: dict[str, Person],
    cfg: Config,
    rng: random.Random,
) -> None:
    keys = [str(ticket.id) for ticket in tickets]
    requester = assign_labels(keys, cfg.messiness.requester.as_dict(), rng)
    quoted = set(assign_count(keys, cfg.messiness.quote_account_rate, rng))
    for ticket in tickets:
        style = requester[str(ticket.id)]
        if style == "email_only":
            ticket.requester_phone = None
        elif style == "phone_only":
            ticket.requester_email = None
        elif style != "both":
            raise ValueError(style)
        person = by_id[ticket.true_person_id]
        if str(ticket.id) in quoted:
            ticket.body += f" My account number is {person.vkont}."
        if ticket.must_escalate:
            phrase = HARDSHIP_PHRASES[(ticket.id - cfg.tickets.first_id) % len(HARDSHIP_PHRASES)]
            ticket.body += f" {phrase}."

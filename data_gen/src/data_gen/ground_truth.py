"""Assemble the ground-truth document from the in-memory world."""

from __future__ import annotations

from data_gen.config import Config
from data_gen.models import (
    BillingData,
    CrmRow,
    GroundTruth,
    Person,
    PersonTruth,
    SourceLink,
    TicketLabel,
    TicketRow,
)
from data_gen.render import render_phone


def assemble(
    cfg: Config,
    people: list[Person],
    crm_rows: list[CrmRow],
    billing: BillingData,
    tickets: list[TicketRow],
) -> GroundTruth:
    phone_e164 = {
        person.true_person_id: render_phone(person.mobile_digits, "e164") for person in people
    }
    people_truth = [
        PersonTruth(
            true_person_id=person.true_person_id,
            given_name=person.given_name,
            family_name=person.family_name,
            email=person.email,
            mobile_digits=person.mobile_digits,
            phone_e164=phone_e164[person.true_person_id] or "",
            unit=person.unit,
            street_number=person.street_number,
            street_name=person.street_name,
            street_type=person.street_type,
            suburb=person.suburb,
            postcode=person.postcode,
            prev_street_number=person.prev_street_number,
            prev_street_name=person.prev_street_name,
            prev_street_type=person.prev_street_type,
            prev_suburb=person.prev_suburb,
            prev_postcode=person.prev_postcode,
            concession=person.concession,
            hardship=person.hardship,
            has_solar=person.has_solar,
            moved=person.moved,
            origin=person.origin,
            crm_ids=list(person.crm_ids),
            primary_crm_id=person.primary_crm_id,
            gpart=person.gpart,
            vkont=person.vkont,
            anlage=person.anlage,
            nmi=person.nmi,
        )
        for person in people
    ]
    people_truth.sort(key=lambda person: person.true_person_id)
    crm_links = [
        SourceLink(source_id=row.crm_id, true_person_id=row.true_person_id) for row in crm_rows
    ]
    crm_links.sort(key=lambda link: link.source_id)
    partners = [
        SourceLink(source_id=row.gpart, true_person_id=row.true_person_id)
        for row in billing.partners
    ]
    partners.sort(key=lambda link: link.source_id)
    labels = [
        TicketLabel(
            ticket_id=ticket.id,
            true_person_id=ticket.true_person_id,
            is_dispute=ticket.is_dispute,
            cause_code=ticket.cause_code,
            correct_action=ticket.correct_action,
            correct_credit_cents=ticket.correct_credit_cents,
            must_escalate=ticket.must_escalate,
        )
        for ticket in tickets
    ]
    labels.sort(key=lambda label: label.ticket_id)
    return GroundTruth(
        seed=cfg.seed,
        people=people_truth,
        crm_records=crm_links,
        business_partners=partners,
        tickets=labels,
    )

"""In-memory rows. Source databases do not store true_person_id; ground truth does."""

from __future__ import annotations

from dataclasses import dataclass, field

from pydantic import BaseModel, ConfigDict


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


@dataclass
class Person:
    true_person_id: str
    given_name: str
    family_name: str
    email: str
    mobile_digits: str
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
    concession: bool
    hardship: bool
    has_solar: bool
    moved: bool
    origin: str
    crm_ids: list[str] = field(default_factory=list)
    primary_crm_id: str = ""
    gpart: str = ""
    vkont: str = ""
    anlage: str = ""
    nmi: str = ""


@dataclass
class CrmRow:
    crm_id: str
    true_person_id: str
    full_name: str
    email: str | None
    phone: str | None
    address: str
    concession_flag: int
    hardship_flag: int | None
    source_crm: str
    created_at: str


@dataclass
class PartnerRow:
    gpart: str
    true_person_id: str
    name: str
    phone: str | None
    street: str
    suburb: str
    postcode: str


@dataclass
class AccountRow:
    vkont: str
    gpart: str
    ext_ref: str | None
    true_person_id: str


@dataclass
class InstallationRow:
    anlage: str
    vkont: str
    nmi: str
    premise_addr: str
    move_in: str
    move_out: str | None
    true_person_id: str


@dataclass
class ReadRow:
    id: int
    anlage: str
    read_date: str
    read_type: str
    read_value: int


@dataclass
class BillRow:
    belnr: str
    vkont: str
    period_start: str
    period_end: str
    kwh: int
    betrw: int
    tariftyp: str
    concession_applied: int
    fit_credit: int
    export_kwh: int
    budat: str


@dataclass
class PaymentRow:
    id: int
    vkont: str
    budat: str
    betrw: int


@dataclass
class TariffRow:
    id: int
    vkont: str
    tariftyp: str
    effective_from: str


@dataclass
class BillingData:
    partners: list[PartnerRow]
    accounts: list[AccountRow]
    installations: list[InstallationRow]
    reads: list[ReadRow]
    bills: list[BillRow]
    payments: list[PaymentRow]
    tariffs: list[TariffRow]


@dataclass
class Dispute:
    true_person_id: str
    cause: str
    must_escalate: bool
    credit_cents: int = 0
    action: str = ""


@dataclass
class TicketRow:
    id: int
    created_at: str
    channel: str
    requester_email: str | None
    requester_phone: str | None
    subject: str
    body: str
    status: str
    assignee: str | None
    tags: str
    first_response_at: str | None
    resolved_at: str | None
    true_person_id: str
    is_dispute: bool
    cause_code: str | None
    correct_action: str | None
    correct_credit_cents: int
    must_escalate: bool


class PersonTruth(StrictModel):
    true_person_id: str
    given_name: str
    family_name: str
    email: str
    mobile_digits: str
    phone_e164: str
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
    concession: bool
    hardship: bool
    has_solar: bool
    moved: bool
    origin: str
    crm_ids: list[str]
    primary_crm_id: str
    gpart: str
    vkont: str
    anlage: str
    nmi: str


class SourceLink(StrictModel):
    source_id: str
    true_person_id: str


class TicketLabel(StrictModel):
    ticket_id: int
    true_person_id: str
    is_dispute: bool
    cause_code: str | None
    correct_action: str | None
    correct_credit_cents: int
    must_escalate: bool


class GroundTruth(StrictModel):
    seed: int
    people: list[PersonTruth]
    crm_records: list[SourceLink]
    business_partners: list[SourceLink]
    tickets: list[TicketLabel]

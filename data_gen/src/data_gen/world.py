"""Build the synthetic world: people, three source systems, ground truth, policy PDFs."""

from __future__ import annotations

import random
from dataclasses import dataclass
from pathlib import Path

from data_gen.billing import build_billing
from data_gen.config import DEFAULT_OUTPUT_DIR, DEFAULT_POLICIES_DIR, Config, load_config
from data_gen.crm import derive_crm
from data_gen.ground_truth import assemble
from data_gen.messiness import apply_messiness
from data_gen.models import BillingData, CrmRow, GroundTruth, TicketRow
from data_gen.people import generate_people
from data_gen.policies import render_policies
from data_gen.tickets import build_tickets, select_cohorts
from data_gen.write_db import write_billing, write_crm, write_ground_truth, write_tickets


@dataclass(frozen=True)
class Summary:
    people: int
    crm_records: int
    partners: int
    bills: int
    tickets: int
    disputes: int
    policies: int
    output_dir: Path

    def line(self) -> str:
        return (
            f"world people={self.people} crm={self.crm_records} partners={self.partners} "
            f"bills={self.bills} tickets={self.tickets} disputes={self.disputes} "
            f"policies={self.policies} dir={self.output_dir}"
        )


def build_world(
    cfg: Config,
    rng: random.Random,
) -> tuple[list[CrmRow], BillingData, list[TicketRow], GroundTruth]:
    """People first, then each system, then messiness. RNG order is this function's order."""
    people = generate_people(cfg, rng)
    crm_rows = derive_crm(people, cfg, rng)
    disputes, noise_ids = select_cohorts(people, cfg, rng)
    billing = build_billing(people, disputes, cfg, rng)
    tickets = build_tickets(people, disputes, noise_ids, cfg, rng)
    apply_messiness(crm_rows, billing, tickets, people, cfg, rng)
    truth = assemble(cfg, people, crm_rows, billing, tickets)
    return crm_rows, billing, tickets, truth


def generate(
    output_dir: Path | None = None,
    *,
    with_policies: bool = True,
    config_path: Path | None = None,
) -> Summary:
    cfg = load_config(config_path)
    crm_rows, billing, tickets, truth = build_world(cfg, random.Random(cfg.seed))
    destination = output_dir or DEFAULT_OUTPUT_DIR
    destination.mkdir(parents=True, exist_ok=True)
    write_crm(destination / "crm.db", crm_rows)
    write_billing(destination / "billing.db", billing)
    write_tickets(destination / "tickets.db", tickets)
    write_ground_truth(destination / "ground_truth.json", truth)
    policy_count = 0
    if with_policies:
        policy_count = len(render_policies(DEFAULT_POLICIES_DIR, destination / "policies"))
    disputes = sum(1 for ticket in truth.tickets if ticket.is_dispute)
    return Summary(
        people=len(truth.people),
        crm_records=len(truth.crm_records),
        partners=len(truth.business_partners),
        bills=len(billing.bills),
        tickets=len(truth.tickets),
        disputes=disputes,
        policies=policy_count,
        output_dir=destination,
    )

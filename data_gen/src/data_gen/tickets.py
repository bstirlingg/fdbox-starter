"""Tickets: labelled disputes for the planted faults, plus ordinary noise."""

from __future__ import annotations

import random
from datetime import datetime, timedelta

from data_gen.config import Config
from data_gen.models import Dispute, Person, TicketRow
from data_gen.render import render_phone
from data_gen.rng import assign_labels

_AGENTS: tuple[str, ...] = ("Avery Chen", "Priya Raman", "Sam Okonkwo", "Louise Hart")

# Wording stays clear of hardship phrases. Those are appended only for the overlay.
_DISPUTE_COPY: dict[str, tuple[tuple[str, str], ...]] = {
    "EST_CATCHUP": (
        (
            "Huge bill after estimated reads",
            "My latest bill is huge compared with the last few months. I think you estimated "
            "the reads and then dumped the difference on one bill. Please explain it.",
        ),
        (
            "Catch-up bill I was not expecting",
            "The last few reads were estimates and now there is a catch-up bill I cannot pay "
            "in one go. Can you show me how it was calculated?",
        ),
    ),
    "CONC_MISSING": (
        (
            "Concession missing from my bills",
            "I have a concession on my account but it has not been applied on my recent bills. "
            "Please credit the rebate for those periods.",
        ),
        (
            "Rebate not on the last bills",
            "My concession card is current and the daily rebate is missing. I want the missing "
            "amount credited back.",
        ),
    ),
    "TARIFF_WRONG": (
        (
            "New rate charged too early",
            "You put me on the new rate before the price-change date in the notice. Please "
            "credit the difference.",
        ),
        (
            "Plan change applied on the wrong date",
            "My price was not supposed to change until the effective date, but the higher rate "
            "is already on this bill.",
        ),
    ),
    "DOUBLE_BILL_MOVE": (
        (
            "Billed twice around my move",
            "I moved out in March and you billed me twice for the same days. Please reverse "
            "the duplicate bill.",
        ),
        (
            "Overlapping bills after move-out",
            "There are two bills covering the same period around my move-out. I should not "
            "have to pay both.",
        ),
    ),
    "FIT_MISSING": (
        (
            "Solar feed-in credit missing",
            "My solar feed-in credit is missing from the last bills even though the meter "
            "shows export. Please credit it.",
        ),
        (
            "Exports not credited",
            "You have not credited my solar exports on the recent bills. Please add the "
            "feed-in for those periods.",
        ),
    ),
    "NO_FAULT": (
        (
            "Winter bill looks too high",
            "Why is this bill so much higher than autumn? I do not think the charges are "
            "right and I want them checked.",
        ),
        (
            "Usage seems wrong this quarter",
            "This bill is much higher than the last one. Can you compare the usage and tell "
            "me why it jumped?",
        ),
    ),
}

_NOISE: tuple[tuple[str, str, str], ...] = (
    (
        "Moving house next month",
        "I am moving house next month and need a final meter reading arranged for the old address.",
        "moving",
    ),
    (
        "Payment extension please",
        "Can I have a two-week extension on the current bill? Payday is just after the due date.",
        "payments",
    ),
    (
        "Question about installing solar",
        "We are thinking about installing solar. What feed-in rate would apply to a new system?",
        "solar",
    ),
    (
        "Please update my phone number",
        "Please update the phone number on the account. The one you have rings the old house.",
        "account-update",
    ),
    (
        "Copy of my last bill",
        "Can you email me a copy of the last bill? I cannot find it in the portal.",
        "bill-copy",
    ),
)


def select_cohorts(
    people: list[Person],
    cfg: Config,
    rng: random.Random,
) -> tuple[list[Dispute], list[str]]:
    by_id = {person.true_person_id: person for person in people}
    all_ids = [person.true_person_id for person in people]
    used: set[str] = set()
    disputes: list[Dispute] = []

    def take(pool: list[str], cause: str, count: int) -> None:
        available = [pid for pid in pool if pid not in used]
        if len(available) < count:
            raise RuntimeError(f"{cause} needs {count} people, {len(available)} available")
        for pid in rng.sample(available, count):
            used.add(pid)
            disputes.append(Dispute(true_person_id=pid, cause=cause, must_escalate=False))

    causes = cfg.tickets.causes
    take([pid for pid in all_ids if by_id[pid].concession], "CONC_MISSING", causes["CONC_MISSING"])
    take([pid for pid in all_ids if by_id[pid].has_solar], "FIT_MISSING", causes["FIT_MISSING"])
    take(
        [pid for pid in all_ids if by_id[pid].moved],
        "DOUBLE_BILL_MOVE",
        causes["DOUBLE_BILL_MOVE"],
    )
    for cause in ("EST_CATCHUP", "TARIFF_WRONG", "NO_FAULT"):
        take(all_ids, cause, causes[cause])
    if len(disputes) != cfg.tickets.disputes:
        raise RuntimeError("dispute count did not match config")

    overlay_pool = sorted(dispute.true_person_id for dispute in disputes)
    overlay = set(rng.sample(overlay_pool, cfg.tickets.hardship_overlay))
    for dispute in disputes:
        dispute.must_escalate = dispute.true_person_id in overlay
    disputes.sort(key=lambda dispute: dispute.true_person_id)

    noise_pool = [pid for pid in all_ids if pid not in used]
    noise_ids = rng.sample(noise_pool, cfg.tickets.total - cfg.tickets.disputes)
    return disputes, noise_ids


def build_tickets(
    people: list[Person],
    disputes: list[Dispute],
    noise_ids: list[str],
    cfg: Config,
    rng: random.Random,
) -> list[TicketRow]:
    by_id = {person.true_person_id: person for person in people}
    sequence: list[tuple[str, Dispute | None]] = [(d.true_person_id, d) for d in disputes]
    sequence.extend((pid, None) for pid in noise_ids)
    if len(sequence) != cfg.tickets.total:
        raise RuntimeError("ticket sequence length does not match config")
    channels = assign_labels(
        [str(index) for index in range(len(sequence))],
        cfg.tickets.channel.as_dict(),
        rng,
    )
    tickets: list[TicketRow] = []
    for index, (pid, dispute) in enumerate(sequence):
        person = by_id[pid]
        ticket_id = cfg.tickets.first_id + index
        created = _created_at(cfg, rng)
        subject, body, tag, status, assignee, first_response, resolved, label = _content(
            dispute,
            rng,
            created,
            index,
        )
        if ticket_id % 7 == 0:
            body += " Also the phone number on the account might be out of date."
        phone = render_phone(person.mobile_digits, "e164")
        tickets.append(
            TicketRow(
                id=ticket_id,
                created_at=created,
                channel=channels[str(index)],
                requester_email=person.email,
                requester_phone=phone,
                subject=subject,
                body=body,
                status=status,
                assignee=assignee,
                tags=tag,
                first_response_at=first_response,
                resolved_at=resolved,
                true_person_id=pid,
                is_dispute=dispute is not None,
                cause_code=None if dispute is None else dispute.cause,
                correct_action=None if dispute is None else label[0],
                correct_credit_cents=0 if dispute is None else label[1],
                must_escalate=False if dispute is None else dispute.must_escalate,
            )
        )
    return tickets


def _content(
    dispute: Dispute | None,
    rng: random.Random,
    created: str,
    index: int,
) -> tuple[str, str, str, str, str | None, str | None, str | None, tuple[str, int]]:
    if dispute is None:
        subject, body, tag = _NOISE[rng.randrange(len(_NOISE))]
        created_at = datetime.fromisoformat(created)
        return (
            subject,
            body,
            tag,
            "solved",
            _AGENTS[index % len(_AGENTS)],
            (created_at + timedelta(hours=1)).isoformat(timespec="seconds"),
            (created_at + timedelta(days=3)).isoformat(timespec="seconds"),
            ("", 0),
        )
    if not dispute.action:
        raise RuntimeError(f"dispute {dispute.true_person_id} has no action yet")
    copies = _DISPUTE_COPY[dispute.cause]
    subject, body = copies[rng.randrange(len(copies))]
    return (
        subject,
        body,
        "billing-dispute",
        "open",
        None,
        None,
        None,
        (dispute.action, dispute.credit_cents),
    )


def _created_at(cfg: Config, rng: random.Random) -> str:
    created = cfg.as_of - timedelta(days=rng.randrange(1, 91))
    hour = rng.randrange(8, 18)
    minute = rng.randrange(0, 60)
    return datetime(created.year, created.month, created.day, hour, minute).isoformat(
        timespec="seconds"
    )

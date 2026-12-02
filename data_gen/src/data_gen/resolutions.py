"""Correct dispute outcomes from brief §4. Credits are integer cents."""

from __future__ import annotations

from datetime import date

from data_gen.dates import period_days

CAUSE_CODES: tuple[str, ...] = (
    "EST_CATCHUP",
    "CONC_MISSING",
    "TARIFF_WRONG",
    "DOUBLE_BILL_MOVE",
    "FIT_MISSING",
    "NO_FAULT",
)

ACTIONS: dict[str, str] = {
    "EST_CATCHUP": "explain_and_offer_payment_plan",
    "CONC_MISSING": "credit_missing_concession",
    "TARIFF_WRONG": "credit_tariff_difference",
    "DOUBLE_BILL_MOVE": "rebill_duplicate",
    "FIT_MISSING": "credit_feed_in",
    "NO_FAULT": "explain_usage_no_credit",
}

ESCALATE_ACTION = "escalate_hardship"

# Customer wording that must force a hardship referral. Kept out of ordinary templates.
HARDSHIP_PHRASES: tuple[str, ...] = (
    "I lost my job and I can't afford this",
    "I can't afford this since I lost my job",
    "I'm on Centrelink and I can't afford this",
    "This is a hardship, I lost my job",
)


def action_for(cause: str, *, must_escalate: bool) -> str:
    if must_escalate:
        return ESCALATE_ACTION
    try:
        return ACTIONS[cause]
    except KeyError as exc:
        raise ValueError(f"unknown cause {cause}") from exc


def concession_cents(start: date, end: date, cents_per_day: int) -> int:
    return period_days(start, end) * cents_per_day


def tariff_difference_cents(kwh: int, wrong_cents_per_kwh: int, right_cents_per_kwh: int) -> int:
    if wrong_cents_per_kwh < right_cents_per_kwh:
        raise ValueError("wrong tariff is cheaper than the rate that should have applied")
    return kwh * (wrong_cents_per_kwh - right_cents_per_kwh)


def feed_in_cents(export_kwh: int, cents_per_kwh: int) -> int:
    return export_kwh * cents_per_kwh

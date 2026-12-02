"""SAP-style billing derived from each person, with the §4 faults planted into it."""

from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import date

from data_gen.config import Config
from data_gen.dates import bill_month_starts, month_end, period_days, previous_month, ymd
from data_gen.models import (
    AccountRow,
    BillingData,
    BillRow,
    Dispute,
    InstallationRow,
    PartnerRow,
    PaymentRow,
    Person,
    ReadRow,
    TariffRow,
)
from data_gen.render import render_address, render_name, render_phone
from data_gen.resolutions import (
    action_for,
    concession_cents,
    feed_in_cents,
    tariff_difference_cents,
)

TARIFF_FLAT = "RES_FLAT"
TARIFF_TOU = "RES_TOU"
READ_ACTUAL = "A"
READ_ESTIMATED = "E"

# Seasonal shape only. The level is nudged by the seeded RNG and then floored.
SEASON_KWH: dict[int, int] = {
    1: 620,
    2: 580,
    3: 420,
    4: 380,
    5: 450,
    6: 780,
    7: 820,
    8: 760,
    9: 480,
    10: 400,
    11: 420,
    12: 640,
}


@dataclass
class MonthUsage:
    start: date
    end: date
    actual_kwh: int
    export_kwh: int
    billed_kwh: int
    read_type: str


def build_billing(
    people: list[Person],
    disputes: list[Dispute],
    cfg: Config,
    rng: random.Random,
) -> BillingData:
    plans = _plans(people, cfg, rng)
    _apply_estimates(plans, disputes, cfg)
    billing = _emit(people, plans, cfg)
    _apply_money_faults(billing, disputes, cfg)
    billing.payments = _payments(billing.bills)
    return billing


def _plans(
    people: list[Person],
    cfg: Config,
    rng: random.Random,
) -> dict[str, list[MonthUsage]]:
    starts = bill_month_starts(cfg.as_of, cfg.population.bill_months)
    floor = cfg.faults.estimated_kwh + cfg.faults.min_actual_above_estimate_kwh
    plans: dict[str, list[MonthUsage]] = {}
    for person in people:
        months: list[MonthUsage] = []
        for start in starts:
            actual = max(SEASON_KWH[start.month] + rng.randint(-25, 25), floor)
            if person.has_solar:
                export = cfg.faults.solar_export_min_kwh
                export += rng.randrange(cfg.faults.solar_export_span)
            else:
                export = 0
            months.append(
                MonthUsage(
                    start=start,
                    end=month_end(start),
                    actual_kwh=actual,
                    export_kwh=export,
                    billed_kwh=actual,
                    read_type=READ_ACTUAL,
                )
            )
        plans[person.true_person_id] = months
    return plans


def _apply_estimates(
    plans: dict[str, list[MonthUsage]],
    disputes: list[Dispute],
    cfg: Config,
) -> None:
    run = cfg.faults.estimated_run_months
    estimated = cfg.faults.estimated_kwh
    for dispute in disputes:
        if dispute.cause != "EST_CATCHUP":
            continue
        plan = plans[dispute.true_person_id]
        shortfall = 0
        for month in plan[-(run + 1) : -1]:
            shortfall += month.actual_kwh - estimated
            month.billed_kwh = estimated
            month.read_type = READ_ESTIMATED
        catch_up = plan[-1]
        catch_up.billed_kwh = catch_up.actual_kwh + shortfall
        catch_up.read_type = READ_ACTUAL
        if shortfall <= 0:
            raise RuntimeError(f"catch-up shortfall was {shortfall} for {dispute.true_person_id}")


def _emit(people: list[Person], plans: dict[str, list[MonthUsage]], cfg: Config) -> BillingData:
    partners: list[PartnerRow] = []
    accounts: list[AccountRow] = []
    installations: list[InstallationRow] = []
    reads: list[ReadRow] = []
    bills: list[BillRow] = []
    tariffs: list[TariffRow] = []
    belnr = 5_000_000_000
    read_id = 1
    tariff_id = 1
    fault_month = previous_month(cfg.rates.tou_effective)
    move_in = ymd(cfg.population.default_move_in)
    flat_from = ymd(cfg.population.flat_tariff_effective)

    for index, person in enumerate(people, start=1):
        person.gpart = f"{1_000_000_000 + index:010d}"
        person.vkont = f"{200_000_000_000 + index:012d}"
        person.anlage = f"{3_000_000_000 + index:010d}"
        person.nmi = f"{4_000_000_000 + index:010d}"
        if not person.primary_crm_id:
            raise RuntimeError(f"{person.true_person_id} has no CRM id")
        canonical = render_address(person, "canonical")
        partners.append(
            PartnerRow(
                gpart=person.gpart,
                true_person_id=person.true_person_id,
                name=render_name(person.given_name, person.family_name, "canonical"),
                phone=render_phone(person.mobile_digits, "e164"),
                street=canonical.street,
                suburb=canonical.suburb,
                postcode=canonical.postcode,
            )
        )
        accounts.append(
            AccountRow(
                vkont=person.vkont,
                gpart=person.gpart,
                ext_ref=person.primary_crm_id,
                true_person_id=person.true_person_id,
            )
        )
        move_out = date(fault_month.year, fault_month.month, 15) if person.moved else None
        installations.append(
            InstallationRow(
                anlage=person.anlage,
                vkont=person.vkont,
                nmi=person.nmi,
                premise_addr=canonical.line,
                move_in=move_in,
                move_out=ymd(move_out) if move_out else None,
                true_person_id=person.true_person_id,
            )
        )
        tariffs.append(
            TariffRow(
                id=tariff_id,
                vkont=person.vkont,
                tariftyp=TARIFF_FLAT,
                effective_from=flat_from,
            )
        )
        tariff_id += 1
        cumulative = 10_000 + index * 17
        for month in plans[person.true_person_id]:
            cumulative += month.billed_kwh
            reads.append(
                ReadRow(
                    id=read_id,
                    anlage=person.anlage,
                    read_date=ymd(month.end),
                    read_type=month.read_type,
                    read_value=cumulative,
                )
            )
            read_id += 1
            betrw, concession, fit = _charge(month, person, cfg)
            belnr += 1
            bills.append(
                BillRow(
                    belnr=f"{belnr:010d}",
                    vkont=person.vkont,
                    period_start=ymd(month.start),
                    period_end=ymd(month.end),
                    kwh=month.billed_kwh,
                    betrw=betrw,
                    tariftyp=TARIFF_FLAT,
                    concession_applied=concession,
                    fit_credit=fit,
                    export_kwh=month.export_kwh,
                    budat=ymd(month.end),
                )
            )
    return BillingData(
        partners=partners,
        accounts=accounts,
        installations=installations,
        reads=reads,
        bills=bills,
        payments=[],
        tariffs=tariffs,
    )


def _charge(month: MonthUsage, person: Person, cfg: Config) -> tuple[int, int, int]:
    usage = month.billed_kwh * cfg.rates.flat_cents_per_kwh
    supply = period_days(month.start, month.end) * cfg.rates.daily_supply_cents
    fit = feed_in_cents(month.export_kwh, cfg.rates.fit_cents_per_kwh) if person.has_solar else 0
    concession = (
        concession_cents(month.start, month.end, cfg.rates.concession_cents_per_day)
        if person.concession
        else 0
    )
    amount = usage + supply - fit - concession
    if amount <= 0:
        raise RuntimeError(f"non-positive bill for {person.true_person_id}")
    return amount, concession, fit


def _apply_money_faults(billing: BillingData, disputes: list[Dispute], cfg: Config) -> None:
    by_vkont: dict[str, list[BillRow]] = {}
    vkont_of: dict[str, str] = {}
    for account in billing.accounts:
        vkont_of[account.true_person_id] = account.vkont
        by_vkont[account.vkont] = []
    for bill in billing.bills:
        by_vkont[bill.vkont].append(bill)
    for rows in by_vkont.values():
        rows.sort(key=lambda bill: (bill.period_start, bill.belnr))

    for dispute in disputes:
        vkont = vkont_of[dispute.true_person_id]
        bills = by_vkont[vkont]
        if dispute.cause == "CONC_MISSING":
            dispute.credit_cents = _strip_concession(bills, cfg.faults.concession_missing_months)
        elif dispute.cause == "FIT_MISSING":
            dispute.credit_cents = _strip_feed_in(bills, cfg.faults.fit_missing_months)
        elif dispute.cause == "TARIFF_WRONG":
            dispute.credit_cents = _apply_early_tariff(billing, bills, cfg)
        elif dispute.cause == "DOUBLE_BILL_MOVE":
            dispute.credit_cents = _duplicate_move_bill(billing, bills, cfg)
        elif dispute.cause in ("EST_CATCHUP", "NO_FAULT"):
            dispute.credit_cents = 0
        else:
            raise ValueError(dispute.cause)
        if dispute.cause in ("CONC_MISSING", "FIT_MISSING", "TARIFF_WRONG", "DOUBLE_BILL_MOVE"):
            if dispute.credit_cents <= 0:
                raise RuntimeError(f"{dispute.cause} credit was {dispute.credit_cents}")
        dispute.action = action_for(dispute.cause, must_escalate=dispute.must_escalate)


def _strip_concession(bills: list[BillRow], months: int) -> int:
    credit = 0
    for bill in bills[-months:]:
        if bill.concession_applied <= 0:
            raise RuntimeError(f"bill {bill.belnr} had no concession to remove")
        credit += bill.concession_applied
        bill.betrw += bill.concession_applied
        bill.concession_applied = 0
    return credit


def _strip_feed_in(bills: list[BillRow], months: int) -> int:
    credit = 0
    for bill in bills[-months:]:
        if bill.fit_credit <= 0 or bill.export_kwh <= 0:
            raise RuntimeError(f"bill {bill.belnr} had no feed-in to remove")
        credit += bill.fit_credit
        bill.betrw += bill.fit_credit
        bill.fit_credit = 0
    return credit


def _apply_early_tariff(billing: BillingData, bills: list[BillRow], cfg: Config) -> int:
    fault_start = ymd(previous_month(cfg.rates.tou_effective))
    matches = [bill for bill in bills if bill.period_start == fault_start]
    if len(matches) != 1:
        raise RuntimeError(f"expected one bill starting {fault_start}")
    bill = matches[0]
    delta = tariff_difference_cents(
        bill.kwh,
        cfg.rates.tou_cents_per_kwh,
        cfg.rates.flat_cents_per_kwh,
    )
    bill.betrw += delta
    bill.tariftyp = TARIFF_TOU
    billing.tariffs.append(
        TariffRow(
            id=max(row.id for row in billing.tariffs) + 1,
            vkont=bill.vkont,
            tariftyp=TARIFF_TOU,
            effective_from=ymd(cfg.rates.tou_effective),
        )
    )
    return delta


def _duplicate_move_bill(billing: BillingData, bills: list[BillRow], cfg: Config) -> int:
    fault_start = ymd(previous_month(cfg.rates.tou_effective))
    matches = [bill for bill in bills if bill.period_start == fault_start]
    if len(matches) != 1:
        raise RuntimeError(f"expected one bill starting {fault_start}")
    original = matches[0]
    belnr = max(int(bill.belnr) for bill in billing.bills) + 1
    copy = BillRow(
        belnr=f"{belnr:010d}",
        vkont=original.vkont,
        period_start=original.period_start,
        period_end=original.period_end,
        kwh=original.kwh,
        betrw=original.betrw,
        tariftyp=original.tariftyp,
        concession_applied=original.concession_applied,
        fit_credit=original.fit_credit,
        export_kwh=original.export_kwh,
        budat=original.budat,
    )
    billing.bills.append(copy)
    bills.append(copy)
    return copy.betrw


def _payments(bills: list[BillRow]) -> list[PaymentRow]:
    latest: dict[str, str] = {}
    for bill in bills:
        current = latest.get(bill.vkont)
        if current is None or bill.period_start > current:
            latest[bill.vkont] = bill.period_start
    payments: list[PaymentRow] = []
    for bill in sorted(bills, key=lambda row: row.belnr):
        if bill.period_start == latest[bill.vkont]:
            continue
        payments.append(
            PaymentRow(
                id=len(payments) + 1,
                vkont=bill.vkont,
                budat=bill.budat,
                betrw=bill.betrw,
            )
        )
    return payments

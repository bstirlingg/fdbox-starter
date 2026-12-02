"""Ground truth joins every source row, and credits match the planted bills."""

from __future__ import annotations

import re
import sqlite3
from datetime import date
from pathlib import Path

from data_gen.billing import READ_ACTUAL, READ_ESTIMATED, TARIFF_FLAT, TARIFF_TOU
from data_gen.config import Config
from data_gen.dates import parse_ymd, period_days, previous_month, ymd
from data_gen.models import GroundTruth, PersonTruth
from data_gen.resolutions import concession_cents, feed_in_cents, tariff_difference_cents
from data_gen.tests.conftest import query


def test_credit_formulas() -> None:
    start, end = date(2026, 3, 1), date(2026, 3, 31)
    assert period_days(start, end) == 31
    assert concession_cents(start, end, 78) == 31 * 78
    assert tariff_difference_cents(100, 38, 32) == 600
    assert feed_in_cents(150, 8) == 1200


def test_every_source_row_is_linked(world_dir: Path, ground_truth: GroundTruth) -> None:
    crm_ids = {row["crm_id"] for row in query(world_dir / "crm.db", "SELECT crm_id FROM customers")}
    assert crm_ids == {link.source_id for link in ground_truth.crm_records}
    partner_rows = query(world_dir / "billing.db", "SELECT GPART FROM business_partners")
    partners = {row["GPART"] for row in partner_rows}
    assert partners == {link.source_id for link in ground_truth.business_partners}
    ticket_ids = {row["id"] for row in query(world_dir / "tickets.db", "SELECT id FROM tickets")}
    assert ticket_ids == {label.ticket_id for label in ground_truth.tickets}
    linked_people = {link.true_person_id for link in ground_truth.crm_records}
    linked_people.update(link.true_person_id for link in ground_truth.business_partners)
    linked_people.update(label.true_person_id for label in ground_truth.tickets)
    assert linked_people <= {person.true_person_id for person in ground_truth.people}


def test_source_databases_do_not_carry_the_answer_key(world_dir: Path) -> None:
    for name in ("crm.db", "billing.db", "tickets.db"):
        connection = sqlite3.connect(world_dir / name)
        try:
            tables = [
                row[0]
                for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")
            ]
            for table in tables:
                info = connection.execute(f"PRAGMA table_info({table})")
                columns = [row[1] for row in info]
                assert all("true_person" not in column.lower() for column in columns)
                if name == "billing.db":
                    assert all("email" not in column.lower() for column in columns)
        finally:
            connection.close()


def test_identifiers_and_hardship_flag(world_dir: Path, ground_truth: GroundTruth) -> None:
    people = {person.true_person_id: person for person in ground_truth.people}
    links = {link.source_id: link.true_person_id for link in ground_truth.crm_records}
    for row in query(world_dir / "crm.db", "SELECT * FROM customers"):
        assert re.fullmatch(r"GW-\d{6}|BRL\d{5}", row["crm_id"])
        person = people[links[row["crm_id"]]]
        assert row["concession_flag"] == int(person.concession)
        if row["source_crm"] == "brolga":
            assert row["hardship_flag"] == int(person.hardship)
        else:
            assert row["source_crm"] == "gullwing"
            assert row["hardship_flag"] is None
    for person in ground_truth.people:
        assert re.fullmatch(r"\d{10}", person.gpart)
        assert re.fullmatch(r"\d{12}", person.vkont)
        assert re.fullmatch(r"\d{10}", person.nmi)
        assert len(person.nmi) == 10


def test_planted_credits_match_the_bills(
    world_dir: Path,
    ground_truth: GroundTruth,
    config: Config,
) -> None:
    people = {person.true_person_id: person for person in ground_truth.people}
    bills = query(world_dir / "billing.db", "SELECT * FROM bills")
    reads = query(world_dir / "billing.db", "SELECT * FROM meter_reads")
    tariffs = query(world_dir / "billing.db", "SELECT * FROM tariff_history")
    installs = query(world_dir / "billing.db", "SELECT * FROM installations")
    by_vkont: dict[str, list] = {}
    for bill in bills:
        by_vkont.setdefault(bill["VKONT"], []).append(bill)
    for rows in by_vkont.values():
        rows.sort(key=lambda bill: (bill["PERIOD_START"], bill["BELNR"]))
    reads_by_anlage: dict[str, list] = {}
    for read in reads:
        reads_by_anlage.setdefault(read["ANLAGE"], []).append(read)
    fault_start = ymd(previous_month(config.rates.tou_effective))
    for label in ground_truth.tickets:
        if not label.is_dispute:
            continue
        person = people[label.true_person_id]
        person_bills = by_vkont[person.vkont]
        if label.cause_code == "CONC_MISSING":
            _assert_concession(person_bills, label.correct_credit_cents, config)
        elif label.cause_code == "FIT_MISSING":
            _assert_feed_in(person_bills, label.correct_credit_cents, config)
        elif label.cause_code == "TARIFF_WRONG":
            _assert_tariff(person_bills, tariffs, label.correct_credit_cents, config, fault_start)
        elif label.cause_code == "DOUBLE_BILL_MOVE":
            _assert_duplicate(person_bills, installs, label.correct_credit_cents, fault_start)
        elif label.cause_code == "EST_CATCHUP":
            _assert_catchup(person, person_bills, reads_by_anlage[person.anlage], config)
        elif label.cause_code == "NO_FAULT":
            _assert_no_fault(person, person_bills, reads_by_anlage[person.anlage], config)
        else:
            raise AssertionError(label.cause_code)


def _assert_concession(bills: list, credit: int, config: Config) -> None:
    months = config.faults.concession_missing_months
    missed = bills[-months:]
    kept = bills[:-months]
    assert missed and kept
    assert all(bill["CONCESSION_APPLIED"] == 0 for bill in missed)
    assert all(bill["CONCESSION_APPLIED"] > 0 for bill in kept)
    rate = config.rates.concession_cents_per_day
    expected = sum(
        concession_cents(parse_ymd(bill["PERIOD_START"]), parse_ymd(bill["PERIOD_END"]), rate)
        for bill in missed
    )
    assert credit == expected


def _assert_feed_in(bills: list, credit: int, config: Config) -> None:
    months = config.faults.fit_missing_months
    missed = bills[-months:]
    kept = bills[:-months]
    rate = config.rates.fit_cents_per_kwh
    assert all(bill["FIT_CREDIT"] == 0 and bill["EXPORT_KWH"] > 0 for bill in missed)
    assert all(bill["FIT_CREDIT"] == feed_in_cents(bill["EXPORT_KWH"], rate) for bill in kept)
    assert credit == sum(feed_in_cents(bill["EXPORT_KWH"], rate) for bill in missed)


def _assert_tariff(
    bills: list,
    tariffs: list,
    credit: int,
    config: Config,
    fault_start: str,
) -> None:
    matches = [bill for bill in bills if bill["PERIOD_START"] == fault_start]
    assert len(matches) == 1
    bill = matches[0]
    assert bill["TARIFTYP"] == TARIFF_TOU
    assert credit == tariff_difference_cents(
        bill["KWH"],
        config.rates.tou_cents_per_kwh,
        config.rates.flat_cents_per_kwh,
    )
    history = [row for row in tariffs if row["VKONT"] == bill["VKONT"]]
    assert any(row["TARIFTYP"] == TARIFF_FLAT for row in history)
    tou = [row for row in history if row["TARIFTYP"] == TARIFF_TOU]
    assert len(tou) == 1
    assert tou[0]["EFFECTIVE_FROM"] == ymd(config.rates.tou_effective)
    assert tou[0]["EFFECTIVE_FROM"] > bill["PERIOD_END"]


def _assert_duplicate(bills: list, installs: list, credit: int, fault_start: str) -> None:
    matches = [bill for bill in bills if bill["PERIOD_START"] == fault_start]
    assert len(matches) == 2
    duplicate = max(matches, key=lambda bill: bill["BELNR"])
    assert credit == duplicate["BETRW"]
    install = next(row for row in installs if row["VKONT"] == duplicate["VKONT"])
    assert install["MOVE_OUT"] is not None
    assert duplicate["PERIOD_START"] <= install["MOVE_OUT"] <= duplicate["PERIOD_END"]


def _assert_catchup(person: PersonTruth, bills: list, reads: list, config: Config) -> None:
    assert person
    estimated = [read for read in reads if read["READ_TYPE"] == READ_ESTIMATED]
    assert len(estimated) >= config.faults.estimated_run_months
    last_read = max(reads, key=lambda read: read["READ_DATE"])
    assert last_read["READ_TYPE"] == READ_ACTUAL
    last_bill = bills[-1]
    assert last_bill["KWH"] > config.faults.estimated_kwh * config.faults.estimated_run_months


def _assert_no_fault(person: PersonTruth, bills: list, reads: list, config: Config) -> None:
    assert len(bills) == config.population.bill_months
    assert all(read["READ_TYPE"] == READ_ACTUAL for read in reads)
    if person.concession:
        assert all(bill["CONCESSION_APPLIED"] > 0 for bill in bills)
    if person.has_solar:
        assert all(bill["FIT_CREDIT"] > 0 for bill in bills)

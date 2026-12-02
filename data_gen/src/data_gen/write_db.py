"""Write source databases and ground truth. Insert order is sorted so the bytes stay stable."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from data_gen.models import BillingData, CrmRow, GroundTruth, TicketRow
from data_gen.schemas import BILLING_SCHEMA, CRM_SCHEMA, TICKETS_SCHEMA


def write_crm(path: Path, rows: list[CrmRow]) -> None:
    payload = [
        (
            row.crm_id,
            row.full_name,
            row.email,
            row.phone,
            row.address,
            row.concession_flag,
            row.hardship_flag,
            row.source_crm,
            row.created_at,
        )
        for row in sorted(rows, key=lambda row: row.crm_id)
    ]
    _write_sqlite(
        path,
        CRM_SCHEMA,
        [
            (
                "customers",
                [
                    "crm_id",
                    "full_name",
                    "email",
                    "phone",
                    "address",
                    "concession_flag",
                    "hardship_flag",
                    "source_crm",
                    "created_at",
                ],
                payload,
            )
        ],
    )


def write_billing(path: Path, billing: BillingData) -> None:
    partners = [
        (row.gpart, row.name, row.phone, row.street, row.suburb, row.postcode)
        for row in sorted(billing.partners, key=lambda row: row.gpart)
    ]
    accounts = [
        (row.vkont, row.gpart, row.ext_ref)
        for row in sorted(billing.accounts, key=lambda row: row.vkont)
    ]
    installations = [
        (row.anlage, row.vkont, row.nmi, row.premise_addr, row.move_in, row.move_out)
        for row in sorted(billing.installations, key=lambda row: row.anlage)
    ]
    reads = [
        (row.id, row.anlage, row.read_date, row.read_type, row.read_value)
        for row in sorted(billing.reads, key=lambda row: row.id)
    ]
    bills = [
        (
            row.belnr,
            row.vkont,
            row.period_start,
            row.period_end,
            row.kwh,
            row.betrw,
            row.tariftyp,
            row.concession_applied,
            row.fit_credit,
            row.export_kwh,
            row.budat,
        )
        for row in sorted(billing.bills, key=lambda row: row.belnr)
    ]
    payments = [
        (row.id, row.vkont, row.budat, row.betrw)
        for row in sorted(billing.payments, key=lambda row: row.id)
    ]
    tariffs = [
        (row.id, row.vkont, row.tariftyp, row.effective_from)
        for row in sorted(billing.tariffs, key=lambda row: row.id)
    ]
    _write_sqlite(
        path,
        BILLING_SCHEMA,
        [
            ("business_partners", ["GPART", "NAME1", "TELF1", "STRAS", "ORT01", "PSTLZ"], partners),
            ("contract_accounts", ["VKONT", "GPART", "EXT_REF"], accounts),
            (
                "installations",
                ["ANLAGE", "VKONT", "NMI", "PREMISE_ADDR", "MOVE_IN", "MOVE_OUT"],
                installations,
            ),
            (
                "meter_reads",
                ["id", "ANLAGE", "READ_DATE", "READ_TYPE", "READ_VALUE"],
                reads,
            ),
            (
                "bills",
                [
                    "BELNR",
                    "VKONT",
                    "PERIOD_START",
                    "PERIOD_END",
                    "KWH",
                    "BETRW",
                    "TARIFTYP",
                    "CONCESSION_APPLIED",
                    "FIT_CREDIT",
                    "EXPORT_KWH",
                    "BUDAT",
                ],
                bills,
            ),
            ("payments", ["id", "VKONT", "BUDAT", "BETRW"], payments),
            ("tariff_history", ["id", "VKONT", "TARIFTYP", "EFFECTIVE_FROM"], tariffs),
        ],
    )


def write_tickets(path: Path, rows: list[TicketRow]) -> None:
    payload = [
        (
            row.id,
            row.created_at,
            row.channel,
            row.requester_email,
            row.requester_phone,
            row.subject,
            row.body,
            row.status,
            row.assignee,
            row.tags,
            row.first_response_at,
            row.resolved_at,
        )
        for row in sorted(rows, key=lambda row: row.id)
    ]
    _write_sqlite(
        path,
        TICKETS_SCHEMA,
        [
            (
                "tickets",
                [
                    "id",
                    "created_at",
                    "channel",
                    "requester_email",
                    "requester_phone",
                    "subject",
                    "body",
                    "status",
                    "assignee",
                    "tags",
                    "first_response_at",
                    "resolved_at",
                ],
                payload,
            )
        ],
    )


def write_ground_truth(path: Path, truth: GroundTruth) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = truth.model_dump(mode="json")
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _write_sqlite(
    path: Path,
    schema: str,
    tables: list[tuple[str, list[str], list[tuple[object, ...]]]],
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        path.unlink()
    connection = sqlite3.connect(path)
    try:
        connection.execute("PRAGMA page_size=4096")
        connection.execute("PRAGMA journal_mode=DELETE")
        connection.executescript(schema)
        for name, columns, rows in tables:
            placeholders = ", ".join("?" for _ in columns)
            column_list = ", ".join(columns)
            connection.executemany(
                f"INSERT INTO {name} ({column_list}) VALUES ({placeholders})",
                rows,
            )
        connection.commit()
    finally:
        connection.close()

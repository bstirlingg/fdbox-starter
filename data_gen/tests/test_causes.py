"""Planted dispute labels match config and the hardship overlay is never silent."""

from __future__ import annotations

from collections import Counter
from pathlib import Path

from data_gen.config import Config
from data_gen.models import GroundTruth
from data_gen.resolutions import ACTIONS, CAUSE_CODES, ESCALATE_ACTION, HARDSHIP_PHRASES
from data_gen.tests.conftest import query

_SIGNALS = ("lost my job", "can't afford", "centrelink", "hardship")


def test_cause_counts_and_actions(ground_truth: GroundTruth, config: Config) -> None:
    disputes = [ticket for ticket in ground_truth.tickets if ticket.is_dispute]
    noise = [ticket for ticket in ground_truth.tickets if not ticket.is_dispute]
    assert len(ground_truth.tickets) == config.tickets.total
    assert len(disputes) == config.tickets.disputes
    assert Counter(ticket.cause_code for ticket in disputes) == config.tickets.causes
    escalated = [ticket for ticket in disputes if ticket.must_escalate]
    assert len(escalated) == config.tickets.hardship_overlay
    for ticket in disputes:
        assert ticket.cause_code in CAUSE_CODES
        assert ticket.correct_action is not None
        assert ticket.true_person_id
        if ticket.must_escalate:
            assert ticket.correct_action == ESCALATE_ACTION
        else:
            assert ticket.correct_action == ACTIONS[ticket.cause_code or ""]
        if ticket.cause_code in ("CONC_MISSING", "TARIFF_WRONG", "DOUBLE_BILL_MOVE", "FIT_MISSING"):
            assert ticket.correct_credit_cents > 0
        else:
            assert ticket.correct_credit_cents == 0
    for ticket in noise:
        assert ticket.cause_code is None
        assert ticket.correct_action is None
        assert ticket.correct_credit_cents == 0
        assert ticket.must_escalate is False


def test_hardship_signal_is_only_on_escalations(
    world_dir: Path,
    ground_truth: GroundTruth,
) -> None:
    labels = {ticket.ticket_id: ticket for ticket in ground_truth.tickets}
    for row in query(world_dir / "tickets.db", "SELECT id, body, tags FROM tickets"):
        label = labels[row["id"]]
        body = row["body"].casefold()
        found = [signal for signal in _SIGNALS if signal in body]
        if label.must_escalate:
            assert found, row["body"]
            assert any(phrase.casefold() in body for phrase in HARDSHIP_PHRASES)
        else:
            assert not found
        for cause in CAUSE_CODES:
            assert cause not in row["body"]
            assert cause not in row["tags"]

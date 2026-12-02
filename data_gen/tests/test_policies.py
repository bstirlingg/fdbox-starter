"""Policy markdown matches the configured limits and renders to PDF."""

from __future__ import annotations

from pathlib import Path

from data_gen.config import DEFAULT_POLICIES_DIR, Config, load_config
from data_gen.policies import render_policies
from data_gen.world import generate


def test_policy_set_and_limits(tmp_path: Path) -> None:
    config = load_config()
    sources = sorted(DEFAULT_POLICIES_DIR.glob("*.md"))
    assert len(sources) == 9
    current = [path for path in sources if "v2023" not in path.name]
    superseded = [path for path in sources if "v2023" in path.name]
    assert len(current) == 8
    assert len(superseded) == 1
    for path in current:
        text = path.read_text(encoding="utf-8")
        assert "Version:" in text
        assert "Effective:" in text
        assert "status: current" in text.lower()
    old = superseded[0].read_text(encoding="utf-8")
    assert "status: superseded" in old.lower()
    assert "Version:" in old and "Effective:" in old
    _assert_amounts(current, old, config)

    pdfs = render_policies(DEFAULT_POLICIES_DIR, tmp_path / "pdfs")
    assert len(pdfs) == 9
    hardship_pdf = next(path for path in pdfs if path.stem.startswith("hardship"))
    assert hardship_pdf.stat().st_size > 500
    assert b"Hardship" in hardship_pdf.read_bytes()

    destination = tmp_path / "world"
    summary = generate(destination, with_policies=True)
    assert summary.policies == 9
    assert len(list((destination / "policies").glob("*.pdf"))) == 9


def _assert_amounts(current: list[Path], superseded: str, config: Config) -> None:
    by_name = {path.name: path.read_text(encoding="utf-8") for path in current}
    rates = config.rates
    assert _money(rates.concession_cents_per_day) in by_name["concessions-v2025.md"]
    assert _money(rates.fit_cents_per_kwh) in by_name["solar-feed-in-v2025.md"]
    tariff = by_name["tariff-changes-v2025.md"]
    assert _money(rates.flat_cents_per_kwh) in tariff
    assert _money(rates.tou_cents_per_kwh) in tariff
    assert _money(rates.daily_supply_cents) in tariff
    goodwill = by_name["goodwill-credits-v2025.md"]
    assert f"frontline cap is ${_whole(rates.goodwill_v2025_frontline_cents)}" in goodwill
    assert f"manager cap is ${_whole(rates.goodwill_v2025_manager_cents)}" in goodwill
    assert f"frontline cap is ${_whole(rates.goodwill_v2023_frontline_cents)}" in superseded
    assert f"manager cap is ${_whole(rates.goodwill_v2023_manager_cents)}" in superseded
    hardship = by_name["hardship-v2025.md"].lower()
    assert "hardship team" in hardship
    assert "must" in hardship
    assert "never auto-resolve" in hardship


def _money(cents: int) -> str:
    return f"${cents / 100:.2f}"


def _whole(cents: int) -> int:
    assert cents % 100 == 0
    return cents // 100

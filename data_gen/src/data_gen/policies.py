"""Render policy markdown to PDF. The markdown stays the source the author edits."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from fpdf import FPDF


def render_policies(source_dir: Path, output_dir: Path) -> list[Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for path in sorted(source_dir.glob("*.md")):
        destination = output_dir / f"{path.stem}.pdf"
        _render_markdown(path.read_text(encoding="utf-8"), destination)
        written.append(destination)
    if not written:
        raise FileNotFoundError(f"no policy markdown in {source_dir}")
    return written


def _render_markdown(text: str, destination: Path) -> None:
    pdf = FPDF(format="A4")
    pdf.set_compression(False)
    pdf.set_creation_date(datetime(2025, 7, 1, tzinfo=UTC))
    pdf.set_auto_page_break(auto=True, margin=18)
    pdf.set_margins(18, 18, 18)
    pdf.set_title(_title(text))
    pdf.set_author("Gullwing Energy")
    pdf.add_page()
    for raw in text.splitlines():
        line = raw.rstrip()
        if not line.strip():
            pdf.ln(3)
            continue
        if line.startswith("# "):
            _write(pdf, line[2:].strip(), 16, bold=True)
        elif line.startswith("## "):
            _write(pdf, line[3:].strip(), 13, bold=True)
        elif line.startswith("### "):
            _write(pdf, line[4:].strip(), 12, bold=True)
        else:
            _write(pdf, line, 11, bold=False)
    pdf.output(destination)


def _title(text: str) -> str:
    for line in text.splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return "Gullwing Energy policy"


def _write(pdf: FPDF, text: str, size: int, *, bold: bool) -> None:
    pdf.set_font("Helvetica", "B" if bold else "", size)
    pdf.multi_cell(0, max(size * 0.45, 5), _latin(text))
    pdf.ln(1)


def _latin(text: str) -> str:
    return text.encode("latin-1", "replace").decode("latin-1")

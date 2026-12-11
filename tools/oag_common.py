"""Shared helpers for the Attorney General opinions pipeline."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "maryland-law" / "oag_opinions"
FIRST_YEAR = 1993  # earlier opinions exist only as bound volumes (out of scope)

_CITE = re.compile(r"(\d{2,3})\s*OAG\s*0*(\d+)", re.I)


def citation_parts(title: str, attachment: str = "") -> tuple[int, int] | None:
    """'110OAG003' / '78 OAG 008' / '79OAG347' -> (volume, first page)."""
    for s in (title, attachment):
        m = _CITE.search(s or "")
        if m:
            return int(m.group(1)), int(m.group(2))
    return None


def cite_text(vol: int, page: int, year: int | str) -> str:
    return f"{vol} Op. Att'y Gen. {page} ({year})"


_NUM = re.compile(r"\b(\d{2})-(\d{3})\b")


def unpublished_number(title: str, attachment: str = "") -> str | None:
    """'96-023 Unpublished' / attachment '96-023' -> '96-023'."""
    for s in (attachment, title):
        m = _NUM.search(s or "")
        if m:
            return f"{m.group(1)}-{m.group(2)}"
    return None


def unpublished_heading(num: str, year) -> str:
    return f"Md. Att'y Gen. Op. No. {num} ({year}) (unpublished)"


def built_attachments() -> set:
    """PDF names already built (from oag_opinions/manifest.json)."""
    import json
    p = OUT / "manifest.json"
    return set(json.loads(p.read_text(encoding="utf-8"))) if p.exists() else set()

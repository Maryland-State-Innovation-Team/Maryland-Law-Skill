"""Shared helpers for the build tools."""
from __future__ import annotations

import re
import unicodedata

ROOT_SKILL_DIR = "maryland-law"

_TRANS = str.maketrans({
    "‘": "'", "’": "'", "‚": "'", "‛": "'",
    "“": '"', "”": '"', "„": '"', "‟": '"',
    "–": "-",  # en dash: MGA uses it in section numbers (1–101)
    "‑": "-", "‐": "-", "−": "-",
    " ": " ", " ": " ", " ": " ", " ": " ", "​": "",
    "﻿": "",
})


def normalize_text(s: str) -> str:
    """Make text grep-friendly: straight quotes, ASCII hyphens, single spaces."""
    s = unicodedata.normalize("NFC", s).translate(_TRANS)
    s = re.sub(r"[ \t]+", " ", s)
    return s.strip()


def slugify(s: str) -> str:
    s = normalize_text(s).lower().replace("&", " and ").replace("'", "")
    s = re.sub(r"[^a-z0-9]+", "-", s)
    return s.strip("-")

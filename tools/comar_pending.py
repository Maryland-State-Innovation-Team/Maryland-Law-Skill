#!/usr/bin/env python3
"""Write maryland-law/regs/PENDING.md: Maryland Register issues that are NOT yet reflected in the
codified COMAR text we built from, and the COMAR chapters they amend.

The codified XML (maryland-dsd/law-xml-codified, branch current-cc-by-nc-sa) is a snapshot "as of"
a date given in its commit subject ("2026-12-04/2026-12-04" = built / as-of). The Register issues
(maryland-dsd/law-xml, us/md/exec/register/<vol>/<issue>.xml) carry an <effective> date and
codify:* instructions naming the COMAR paths they change. Any issue effective after the as-of date is
listed, split into "already in effect" and "scheduled".
"""
from __future__ import annotations

import datetime as dt
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCES = ROOT / "sources"
OUT = ROOT / "maryland-law" / "regs" / "PENDING.md"


def as_of_date() -> dt.date:
    info = (SOURCES / "regs_commit.txt").read_text(encoding="utf-8").strip()
    m = re.search(r"(\d{4}-\d{2}-\d{2})/(\d{4}-\d{2}-\d{2})", info)
    if m:
        return dt.date.fromisoformat(m.group(2))
    m = re.search(r"\d{4}-\d{2}-\d{2}", info)  # fall back to the commit date
    return dt.date.fromisoformat(m.group(0))


def issues(register: Path):
    for f in register.glob("*/[0-9]*.xml"):
        t = f.read_text(encoding="utf-8")
        num = re.search(r"<num>([^<]+)</num>", t)
        eff = re.search(r"<effective>(\d{4}-\d{2}-\d{2})", t)
        if not (num and eff):
            continue
        chapters = set()
        for path in re.findall(r'<codify:[a-z-]+\b[^>]*\bpath="([^"]+)"', t):
            parts = path.strip("|").split("|")
            if len(parts) >= 3 and re.fullmatch(r"\d{2}[A-Z]?", parts[0]):
                chapters.add(".".join(parts[:3]))
        yield num.group(1).replace("-", ":"), dt.date.fromisoformat(eff.group(1)), sorted(chapters)


def main() -> int:
    register = SOURCES / "law-xml" / "us" / "md" / "exec" / "register"
    if not register.is_dir():
        print("law-xml not found; skipping PENDING.md", file=sys.stderr)
        return 0
    as_of = as_of_date()
    today = dt.date.today()
    pend = sorted((i for i in issues(register) if i[1] > as_of), key=lambda x: x[1])
    lines = ["# COMAR changes not yet reflected in this copy", "",
             f"The COMAR text in this folder is the Division of State Documents' codified text **as of {as_of}**.",
             "Maryland Register issues effective after that date are listed below with the COMAR chapters they",
             "amend. For any chapter listed here, the text in this skill may be out of date: check the chapter on",
             "<https://regs.maryland.gov/> and the Register issue before relying on it.", ""]
    if not pend:
        lines += [f"None found: every Maryland Register issue in maryland-dsd/law-xml with an effective date "
                  f"after {as_of} is already reflected (checked {today}).", ""]
    for label, rows in (("In effect but not reflected here", [p for p in pend if p[1] <= today]),
                        ("Scheduled (published, effective in the future)", [p for p in pend if p[1] > today])):
        if not rows:
            continue
        lines += [f"## {label}", ""]
        for num, eff, chapters in rows:
            lines.append(f"- Md. R. {num} (effective {eff}): " + (", ".join(f"COMAR {c}" for c in chapters) or "no COMAR chapters"))
        lines.append("")
    lines += ["Machine-readable list (one chapter per line) used by scripts/mdlaw.py:", "", "```"]
    for num, eff, chapters in pend:
        for c in chapters:
            lines.append(f"{c} {num} {eff}")
    lines += ["```", ""]
    OUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"PENDING.md: as of {as_of}; {len(pend)} Register issue(s) not reflected")
    return 0


if __name__ == "__main__":
    sys.exit(main())

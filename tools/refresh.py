#!/usr/bin/env python3
"""End-to-end refresh: update sources, rebuild all Markdown, write SOURCES.md.

  python tools/refresh.py              # full refresh (re-downloads every statute section)
  python tools/refresh.py --no-fetch   # rebuild from the existing cache only
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
SOURCES = ROOT / "sources"
REGS_REPO = "https://github.com/maryland-dsd/law-xml-codified.git"


def run(*cmd, **kw):
    print("+", " ".join(map(str, cmd)), flush=True)
    return subprocess.run(list(map(str, cmd)), check=True, **kw)


def update_regs_repo():
    dest = SOURCES / "law-xml-codified"
    if (dest / ".git").exists():
        run("git", "-C", dest, "fetch", "--depth", "1", "origin")
        run("git", "-C", dest, "reset", "--hard", "FETCH_HEAD")
    else:
        SOURCES.mkdir(exist_ok=True)
        run("git", "clone", "--depth", "1", REGS_REPO, dest)


def count(pattern: str, folder: str) -> int:
    n = 0
    for f in (ROOT / "maryland-law" / folder).rglob("*.md"):
        n += f.read_text(encoding="utf-8").count(pattern)
    return n


def write_sources_md():
    today = dt.date.today().isoformat()
    commit = (SOURCES / "regs_commit.txt").read_text().strip() if (SOURCES / "regs_commit.txt").exists() else "unknown"
    n_stat = count("\n## Md. Code, ", "statute")
    n_const = count("\n## Md. Const., ", "constitution")
    n_regs = count("\n## COMAR ", "regs")
    text = f"""# Data sources and version

Data version: **{today.replace("-", ".")}**

| Folder | What | Source of truth | Retrieved | Units |
|---|---|---|---|---|
| `constitution/` | Constitution of Maryland and Declaration of Rights | Maryland General Assembly, <https://mgaleg.maryland.gov/mgawebsite/Laws/Statutes> (article codes `c0`-`c20`) | {today} | {n_const} sections |
| `statute/` | Annotated Code of Maryland (all 36 articles) | Maryland General Assembly, <https://mgaleg.maryland.gov/mgawebsite/Laws/Statutes> | {today} | {n_stat} sections |
| `regs/` | Code of Maryland Regulations (COMAR), incl. Executive Orders (COMAR 01.01) | Maryland Division of State Documents, <https://regs.maryland.gov/> via <https://github.com/maryland-dsd/law-xml-codified> (commit `{commit}`) | {today} | {n_regs} regulations |

Every section in these folders carries its own `Source:` URL pointing to the official page.

## Licensing of the data

- Statutes and Constitution: published by the Maryland General Assembly / Department of Legislative Services.
  The text of the law is not subject to copyright; follow mgaleg.maryland.gov terms of use.
- COMAR: "licensed under the CC BY-NC-SA 4.0 license with copyright held by the State of Maryland ...
  will be dedicated to the public domain under the CC0 1.0 license 180 days after publication."
  (from the maryland-dsd/law-xml-codified repository). Non-commercial use, attribution, share-alike.

## Known gaps

- Statute text reflects the MGA website on the retrieval date ("enactments=false": current law, not
  enactments with future effective dates). Sections marked `Status: TEXT NOT AVAILABLE` returned
  "File Not Found" on the MGA site at build time.
- The MGA HTML does not include title/subtitle names or section catchlines for statutes.
- COMAR tables are flattened to Markdown tables; images and PDF attachments are linked, not included.
- No case law, Attorney General opinions, local (county/municipal) codes, or session laws.
"""
    (ROOT / "maryland-law" / "SOURCES.md").write_text(text, encoding="utf-8")
    print(f"SOURCES.md: {n_const} const sections, {n_stat} statute sections, {n_regs} regulations")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-fetch", action="store_true")
    ap.add_argument("--workers", type=int, default=5)
    a = ap.parse_args()
    py = sys.executable
    if not a.no_fetch:
        update_regs_repo()
        run(py, TOOLS / "fetch_statutes.py", "--force", "--workers", a.workers)
    run(py, TOOLS / "build_statutes.py")
    run(py, TOOLS / "build_regs.py")
    write_sources_md()
    return 0


if __name__ == "__main__":
    sys.exit(main())

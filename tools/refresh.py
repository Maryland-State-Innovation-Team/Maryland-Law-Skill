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
# The repository's default branch is an old snapshot; DSD publishes the latest codified text to this branch
# (CC BY-NC-SA 4.0). "trailing-180-days-cc0" is the public-domain copy, 180 days behind.
REGS_BRANCH = "current-cc-by-nc-sa"
REGISTER_REPO = "https://github.com/maryland-dsd/law-xml.git"  # Maryland Register issues (for PENDING.md)


def shallow_clone(url: str, dest: Path, branch: str | None = None):
    """Clone (or update) a shallow single-branch copy of a public GitHub repo."""
    if (dest / ".git").exists():
        ref = branch or "HEAD"
        run("git", "-C", dest, "fetch", "--depth", "1", "origin", ref)
        run("git", "-C", dest, "reset", "--hard", "FETCH_HEAD")
    else:
        SOURCES.mkdir(exist_ok=True)
        cmd = ["git", "clone", "--depth", "1"] + (["--branch", branch] if branch else []) + [url, dest]
        run(*cmd)


def update_regs_repo():
    shallow_clone(REGS_REPO, SOURCES / "law-xml-codified", REGS_BRANCH)
    shallow_clone(REGISTER_REPO, SOURCES / "law-xml")


def count(pattern: str, folder: str) -> int:
    n = 0
    for f in (ROOT / "maryland-law" / folder).rglob("*.md"):
        n += f.read_text(encoding="utf-8").count(pattern)
    return n


def write_sources_md():
    today = dt.date.today().isoformat()
    commit = (SOURCES / "regs_commit.txt").read_text().strip() if (SOURCES / "regs_commit.txt").exists() else "unknown"
    m = re.search(r"\d{4}-\d{2}-\d{2}/(\d{4}-\d{2}-\d{2})", commit)
    as_of = m.group(1) if m else "unknown"
    commit_id = commit.split()[0] if commit != "unknown" else commit
    pending = (ROOT / "maryland-law" / "regs" / "PENDING.md")
    n_pending = len(re.findall(r"^- Md\. R\.", pending.read_text(encoding="utf-8"), re.M)) if pending.exists() else 0
    n_stat = count("\n## Md. Code, ", "statute")
    n_const = count("\n## Md. Const., ", "constitution")
    n_regs = count("\n## COMAR ", "regs")
    n_oag = count("\n## ", "oag_opinions")
    text = f"""# Data sources and version

Data version: **{today.replace("-", ".")}**

| Folder | What | Source of truth | Retrieved | Units |
|---|---|---|---|---|
| `constitution/` | Constitution of Maryland and Declaration of Rights | Maryland General Assembly, <https://mgaleg.maryland.gov/mgawebsite/Laws/Statutes> (article codes `c0`-`c20`) | {today} | {n_const} sections |
| `statute/` | Annotated Code of Maryland (all 36 articles) | Maryland General Assembly, <https://mgaleg.maryland.gov/mgawebsite/Laws/Statutes> | {today} | {n_stat} sections |
| `regs/` | Code of Maryland Regulations (COMAR), incl. Executive Orders (COMAR 01.01) | Maryland Division of State Documents, <https://regs.maryland.gov/> via <https://github.com/maryland-dsd/law-xml-codified/tree/current-cc-by-nc-sa> (commit `{commit_id}`) - **codified text as of {as_of}** | {today} | {n_regs} regulations |
| `oag_opinions/` | Opinions of the Attorney General of Maryland, 1993-present (published and unpublished) | Office of the Attorney General, <https://oag.maryland.gov/resources-info/Pages/search-opinions.aspx> (text extracted from the official PDFs) | {today} | {n_oag} opinions |

Every section in these folders carries its own `Source:` URL pointing to the official page.

**COMAR currency:** the codified COMAR text is current as of **{as_of}**. Maryland Register issues effective
after that date that are not reflected here: **{n_pending}** - see `regs/PENDING.md` (built from
<https://github.com/maryland-dsd/law-xml>); `scripts/mdlaw.py` warns when you open an affected chapter.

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
- COMAR lags the Maryland Register by the time it takes DSD to publish codified text (see above).
- COMAR tables are flattened to Markdown tables; images and PDF attachments are linked, not included.
- AG opinions: text is machine-extracted from PDFs (some 1990s PDFs are scanned with OCR); footnotes are
  inline as "[Footnote N]"; opinions before 1993 (bound volumes 1-77) are not included.
- AG opinions: text is machine-extracted from the official PDFs (some 1990s PDFs are scans with OCR text);
  footnotes appear inline as "[Footnote N]"; opinions before 1993 (bound volumes 1-77) are not included.
  19 scanned attachments to 2008 opinions (correspondence, earlier advice letters) were OCR'd with tesseract
  and appear as "### Attachment to ..." blocks; OCR text may contain errors.
  Opinions are advisory, not binding, and may be outdated by later law.
- No case law, local (county/municipal) codes, or session laws.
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
    run(py, TOOLS / "comar_pending.py")
    if not a.no_fetch:
        # polite and incremental: only new opinions; exit code 3 = rate limited (keep what we have)
        rc = subprocess.run([py, str(TOOLS / "fetch_oag.py")]).returncode
        if rc == 3:
            print("WARNING: oag.maryland.gov rate-limited the download; new opinions will be picked up next run")
        elif rc:
            raise SystemExit(rc)
    run(py, TOOLS / "build_oag.py")
    write_sources_md()
    return 0


if __name__ == "__main__":
    sys.exit(main())

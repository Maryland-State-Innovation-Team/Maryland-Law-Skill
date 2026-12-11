#!/usr/bin/env python3
"""Download Opinions of the Attorney General of Maryland (1993-present) from oag.maryland.gov.

The OAG's "Search Opinions" page builds its table from a public SharePoint list; we read the same
list (one request), then download each opinion PDF:

    sources/oag/catalog.json
    sources/oag/pdf/<year>/<attachment>.pdf

Only opinions not already present in maryland-law/oag_opinions/ are downloaded, unless --all.
Pre-1993 bound volumes (Volume01_1916 ... Volume77_1992) are skipped (out of scope).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
from oag_common import FIRST_YEAR, built_attachments  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "sources" / "oag"
SITE = "https://oag.maryland.gov"
LIST = (SITE + "/resources-info/_api/web/lists/getbytitle('Search-Opinions')/items"
        "?$top=5000&$select=Title,Year,Summary,Attachment")
PDF = SITE + "/resources-info/Documents/pdfs/Opinions/{year}/{name}.pdf"
UA = "Maryland-Law-Skill/1.0 (open-source research dataset; +https://github.com/Maryland-State-Innovation-Team/Maryland-Law-Skill)"


class RateLimited(Exception):
    pass


def get(s: requests.Session, url: str, **kw) -> requests.Response:
    """One polite GET. Stops (raises RateLimited) on 429/403 or a challenge page - never hammers."""
    for attempt in range(3):
        try:
            r = s.get(url, timeout=120, **kw)
        except requests.RequestException as e:
            print(f"  network error {url}: {e}; waiting 60 s", file=sys.stderr, flush=True)
            time.sleep(60)
            continue
        if r.status_code in (429, 403, 503) or b"Just a moment" in r.content[:2000]:
            raise RateLimited(f"{r.status_code} at {url}")
        return r
    raise RuntimeError(f"failed: {url}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--all", action="store_true", help="download every PDF, even if already built")
    ap.add_argument("--delay", type=float, default=20.0, help="seconds between PDF requests (default 20)")
    a = ap.parse_args()
    s = requests.Session()
    s.headers["User-Agent"] = UA
    CACHE.mkdir(parents=True, exist_ok=True)
    try:
        r = get(s, LIST, headers={"Accept": "application/json;odata=verbose"})
        items = r.json()["d"]["results"]
        (CACHE / "catalog.json").write_text(json.dumps(items, indent=1), encoding="utf-8")
    except RateLimited as e:
        if not (CACHE / "catalog.json").exists():
            print(f"STOPPED: rate limited fetching the catalog ({e})")
            return 3
        print(f"catalog request rate limited ({e}); using cached catalog.json")
        items = json.loads((CACHE / "catalog.json").read_text(encoding="utf-8"))
    have = set() if a.all else built_attachments()
    todo = []
    for it in items:
        year = str(it.get("Year") or "")
        name = (it.get("Attachment") or "").strip()
        if not year.isdigit() or int(year) < FIRST_YEAR or not name:
            continue
        if f"{year}/{name}" in have:
            continue
        dest = CACHE / "pdf" / year / f"{name}.pdf"
        if dest.exists() and dest.stat().st_size > 1000:
            continue
        todo.append((year, name, dest))
    print(f"catalog: {len(items)} entries; {len(todo)} PDFs to download")

    problems, done = [], 0
    for i, (year, name, dest) in enumerate(todo):
        if i:
            time.sleep(a.delay)
        try:
            r = get(s, PDF.format(year=year, name=name))
        except RateLimited as e:
            print(f"STOPPED: rate limited ({e}). {done} downloaded this run, {len(todo) - i} remaining; "
                  "rerun later to resume.", flush=True)
            return 3
        if r.status_code != 200 or not r.content.startswith(b"%PDF"):
            problems.append(f"MISSING {year}/{name} ({r.status_code})")
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(r.content)
        done += 1
        if done % 25 == 0:
            print(f"  {done}/{len(todo)}", flush=True)
    for p in problems:
        print("  " + p, file=sys.stderr)
    print(f"downloaded {done}; {len(problems)} missing")
    return 0


if __name__ == "__main__":
    sys.exit(main())

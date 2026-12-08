#!/usr/bin/env python3
"""Download the Annotated Code of Maryland and the Maryland Constitution from
the Maryland General Assembly website (mgaleg.maryland.gov).

For every article listed on https://mgaleg.maryland.gov/mgawebsite/Laws/Statutes
we call the site's JSON API to enumerate sections, then fetch each section's
HTML page and cache only the statute-text fragment:

    sources/mgaleg/<article>/_sections.json
    sources/mgaleg/<article>/<section>.html

Run tools/build_statutes.py afterwards to turn the cache into Markdown.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import requests

BASE = "https://mgaleg.maryland.gov/mgawebsite"
UA = "Maryland-Law-Skill/1.0 (open-source research dataset; +https://github.com/Maryland-State-Innovation-Team/Maryland-Law-Skill)"
ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "sources" / "mgaleg"

_local = threading.local()


def session() -> requests.Session:
    s = getattr(_local, "s", None)
    if s is None:
        s = requests.Session()
        s.headers["User-Agent"] = UA
        _local.s = s
    return s


def get(url: str, params: dict | None = None, tries: int = 6) -> requests.Response:
    delay = 2.0
    for attempt in range(tries):
        try:
            r = session().get(url, params=params, timeout=60)
            if r.status_code == 200:
                return r
            if r.status_code not in (429, 500, 502, 503, 504):
                r.raise_for_status()
        except requests.RequestException as e:  # network hiccup
            if attempt == tries - 1:
                raise
            print(f"  retry {url} {params}: {e}", file=sys.stderr)
        time.sleep(delay)
        delay *= 2
    raise RuntimeError(f"failed after {tries} tries: {url} {params}")


def list_articles() -> list[tuple[str, str]]:
    """Return [(code, display name)] from the first <select id="Articles">."""
    page = get(f"{BASE}/Laws/Statutes").text
    m = re.search(r'<select[^>]*id="Articles"[^>]*>(.*?)</select>', page, re.S)
    if not m:
        raise RuntimeError("could not find article dropdown on Statutes page")
    out = []
    for code, label in re.findall(r'<option[^>]*value="([^"]+)"[^>]*>([^<]*)</option>', m.group(1)):
        label = html.unescape(label).strip()
        label = re.sub(r"\s*-\s*\([^)]*\)\s*$", "", label)  # drop " - (gag)"
        out.append((code, label))
    return out


def list_sections(code: str) -> list[str]:
    r = get(f"{BASE}/api/Laws/GetSections", {"articleCode": code, "enactments": "false"})
    return [d["DisplayText"] for d in r.json()]


NOT_FOUND = "<html><!-- MGA returned 'File Not Found' for this section --></html>"


def extract_fragment(page: str) -> str:
    m = re.search(r'<div id="StatuteText">\s*(<html>.*?</html>)', page, re.S)
    if m:
        return m.group(1)
    if "File Not Found" in page:
        return NOT_FOUND
    raise ValueError("StatuteText div not found")


def safe_name(section: str) -> str:
    return re.sub(r"[^A-Za-z0-9.\-]", "_", section)


def fetch_section(code: str, section: str, force: bool) -> bool:
    path = CACHE / code / f"{safe_name(section)}.html"
    if path.exists() and not force and "File Not Found" not in path.read_text(encoding="utf-8"):
        return False
    r = get(f"{BASE}/Laws/StatuteText", {"article": code, "section": section, "enactments": "false"})
    frag = extract_fragment(r.text)
    path.write_text(frag, encoding="utf-8")
    return True


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--articles", nargs="*", help="only these article codes (e.g. gcr c0)")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--force", action="store_true", help="re-download sections already cached")
    args = ap.parse_args()

    CACHE.mkdir(parents=True, exist_ok=True)
    articles = list_articles()
    (CACHE / "_articles.json").write_text(json.dumps(articles, indent=1), encoding="utf-8")
    if args.articles:
        articles = [a for a in articles if a[0] in set(args.articles)]

    jobs = []
    for code, name in articles:
        secs = list_sections(code)
        d = CACHE / code
        d.mkdir(exist_ok=True)
        # remove cached sections that no longer exist (repealed / renumbered)
        keep = {f"{safe_name(s)}.html" for s in secs}
        for old in d.glob("*.html"):
            if old.name not in keep:
                old.unlink()
        (d / "_sections.json").write_text(json.dumps(secs), encoding="utf-8")
        print(f"{code:6} {len(secs):5} sections  {name}", flush=True)
        jobs += [(code, s) for s in secs]

    done = fetched = 0
    failures = []
    with ThreadPoolExecutor(args.workers) as ex:
        futs = {ex.submit(fetch_section, c, s, args.force): (c, s) for c, s in jobs}
        for f in as_completed(futs):
            done += 1
            try:
                fetched += f.result()
            except Exception as e:  # keep going; report at the end
                failures.append((futs[f], repr(e)))
            if done % 1000 == 0:
                print(f"  {done}/{len(jobs)} ({fetched} downloaded)", flush=True)
    print(f"done: {len(jobs)} sections, {fetched} downloaded, {len(failures)} failures")
    for (c, s), e in failures[:50]:
        print(f"  FAILED {c} {s}: {e}", file=sys.stderr)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())

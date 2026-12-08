#!/usr/bin/env python3
"""Retrieval benchmark for scripts/mdlaw.py search.

For each question in evals/questions.json, run the search tool on (a) the raw question and
(b) the optional "query" field (a keyword reformulation, as the search guide recommends), and report
whether any gold provision appears in the top-k results.

  python evals/run_search_eval.py [-k 10] [--ids res-01 agy-03] [--scope-hint]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "maryland-law" / "scripts"))
import mdlaw  # noqa: E402


def gold_matchers(gold: list[str]):
    """Return predicates over (file, heading) for each gold citation."""
    preds = []
    for g in gold:
        f, rx, err = mdlaw.lookup(g)
        if err or f is None:
            print(f"  ! gold citation does not resolve: {g}: {err}", file=sys.stderr)
            continue
        if rx is None or rx.pattern.startswith("^# "):  # whole chapter/article: any section in it
            ch = re.search(r"(\d{2}[A-Z]?\.\d{2}\.\d{2,4})\s*$", g)
            prefix = f"COMAR {ch.group(1)}." if ch else None
            preds.append(lambda file, heading, f=f, p=prefix: file == f and (p is None or heading.startswith(p)))
        else:
            preds.append(lambda file, heading, f=f, rx=rx: file == f and rx.match("## " + heading))
    return preds


def rank_of(results, preds):
    for i, (_, sec, _, _) in enumerate(results, 1):
        if any(p(sec.file, sec.heading) for p in preds):
            return i
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-k", type=int, default=10)
    ap.add_argument("--ids", nargs="*")
    ap.add_argument("--data", help="alternate copy of the maryland-law folder (e.g. on a faster disk)")
    a = ap.parse_args()
    if a.data:
        mdlaw.DATA = Path(a.data).resolve()
    qs = json.loads((ROOT / "evals" / "questions.json").read_text(encoding="utf-8"))
    if a.ids:
        qs = [q for q in qs if q["id"] in a.ids]
    tot = {"raw": 0, "query": 0}
    n_query = 0
    for q in qs:
        preds = gold_matchers(q["gold"])
        res, _ = mdlaw.search(q["question"], limit=a.k)
        r_raw = rank_of(res, preds)
        tot["raw"] += r_raw is not None
        line = f"{q['id']:7} raw@{a.k}: {str(r_raw or '-'):>2}"
        if q.get("query"):
            n_query += 1
            kw = {}
            if q.get("scope"):
                kw["scope"] = q["scope"]
            res2, _ = mdlaw.search(q["query"], limit=a.k, **kw)
            r_q = rank_of(res2, preds)
            tot["query"] += r_q is not None
            line += f"   query@{a.k}: {str(r_q or '-'):>2}  ({q['query']!r}{' --scope ' + q['scope'] if q.get('scope') else ''})"
        print(line, flush=True)
    print(f"\nraw question hit@{a.k}: {tot['raw']}/{len(qs)}")
    if n_query:
        print(f"reformulated query hit@{a.k}: {tot['query']}/{n_query}")


if __name__ == "__main__":
    main()

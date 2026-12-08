#!/usr/bin/env python3
"""Search and cite the bundled Maryland law text (Python 3.8+, standard library only).

  mdlaw.py search "security deposit interest" [--scope statute|regs|constitution] [--in real-property] [-n 15]
  mdlaw.py get "RP 8-203"            # also: "Real Property § 8-203", "COMAR 10.09.24.02",
                                     #       "Md. Const. art. IV, § 1", "Decl. of Rights art. 24"
  mdlaw.py toc real-property 8       # first line of every section in Real Property Title 8
  mdlaw.py toc "COMAR 26.11"         # chapters in a COMAR title/subtitle

RESEARCH USE ONLY. This is an unofficial copy of Maryland law; it is not legal advice and does
not reflect case law or judicial interpretation. Verify against the Source URL printed with each hit.
"""
from __future__ import annotations

import argparse
import bisect
import math
import re
import sys
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent
SCOPES = ("constitution", "statute", "regs")

# MGA article code -> (folder, common abbreviations). Two-letter codes are those used by
# Maryland courts (e.g. "CR § 3-202"); Bluebook forms are also accepted.
ARTICLES = {
    "gag": ("agriculture", ["ag", "agric", "agriculture"]),
    "gab": ("alcoholic-beverages-and-cannabis", ["ab", "abc", "alc bev", "alc bev & cannabis", "alcoholic beverages"]),
    "gbo": ("business-occupations-and-professions", ["bop", "bo", "bus occ", "bus occ & prof", "business occupations"]),
    "gbr": ("business-regulation", ["br", "bus reg", "business regulation"]),
    "gcl": ("commercial-law", ["cl", "com law", "comm law", "commercial law"]),
    "gca": ("corporations-and-associations", ["ca", "corps & ass'ns", "corps & assns", "corporations"]),
    "gcs": ("correctional-services", ["cs", "corr servs", "correctional services"]),
    "gcj": ("courts-and-judicial-proceedings", ["cj", "cjp", "cts & jud proc", "courts", "courts & judicial proceedings"]),
    "gcr": ("criminal-law", ["cr", "crim law", "criminal law"]),
    "gcp": ("criminal-procedure", ["cp", "crim proc", "criminal procedure"]),
    "gec": ("economic-development", ["ec", "econ dev", "economic development"]),
    "ged": ("education", ["ed", "educ", "education"]),
    "gel": ("election-law", ["el", "elec law", "election law"]),
    "gen": ("environment", ["en", "envir", "envt", "environment"]),
    "get": ("estates-and-trusts", ["et", "est & trusts", "estates & trusts", "estates and trusts"]),
    "gfl": ("family-law", ["fl", "fam law", "family law"]),
    "gfi": ("financial-institutions", ["fi", "fin inst", "financial institutions"]),
    "ggp": ("general-provisions", ["gp", "gen provis", "general provisions"]),
    "ghg": ("health-general", ["hg", "health-gen", "health gen", "health - general", "health general"]),
    "gho": ("health-occupations", ["ho", "health occ", "health occupations"]),
    "ghs": ("housing-and-community-development", ["hs", "hcd", "hous & cmty dev", "housing"]),
    "ghu": ("human-services", ["hu", "hum servs", "human services"]),
    "gin": ("insurance", ["in", "ins", "insurance"]),
    "gle": ("labor-and-employment", ["le", "lab & empl", "labor & employment", "labor"]),
    "glu": ("land-use", ["lu", "land use"]),
    "glg": ("local-government", ["lg", "local gov't", "local govt", "local government"]),
    "gnr": ("natural-resources", ["nr", "nat res", "natural resources"]),
    "gps": ("public-safety", ["ps", "pub safety", "public safety"]),
    "gpu": ("public-utilities", ["pu", "pua", "pub util", "public utilities", "public utility companies"]),
    "grp": ("real-property", ["rp", "real prop", "real property"]),
    "gsf": ("state-finance-and-procurement", ["sf", "sfp", "state fin & proc", "state finance"]),
    "gsg": ("state-government", ["sg", "state gov't", "state govt", "state government"]),
    "gsp": ("state-personnel-and-pensions", ["sp", "spp", "state pers & pens", "state personnel"]),
    "gtg": ("tax-general", ["tg", "tax-gen", "tax gen", "tax - general", "tax general"]),
    "gtp": ("tax-property", ["tp", "tax-prop", "tax prop", "tax - property", "tax property"]),
    "gtr": ("transportation", ["tr", "transp", "transportation"]),
}

STOP = set("a an and are as at be by can do does for from has have how i if in is it its may "
           "maryland md of on or that the their there this to under what when where which who "
           "with would should my our your me we you".split())


def norm(s: str) -> str:
    return (s.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
            .replace("–", "-").replace("—", "-"))


# --------------------------------------------------------------------------- loading
class Section:
    __slots__ = ("heading", "file", "line", "start", "end")

    def __init__(self, heading, file, line, start, end):
        self.heading, self.file, self.line, self.start, self.end = heading, file, line, start, end


def split_sections(text: str):
    """Yield (heading, line_no, start, end) for every '## ' section in a Markdown file."""
    starts = [m.start() for m in re.finditer(r"^## ", text, re.M)]
    for i, s in enumerate(starts):
        e = starts[i + 1] if i + 1 < len(starts) else len(text)
        heading = text[s + 3:text.index("\n", s)].strip()
        yield heading, text.count("\n", 0, s) + 1, s, e


def files_for(scope: str | None, within: str | None):
    scopes = [scope] if scope else SCOPES
    for sc in scopes:
        root = DATA / sc
        if not root.is_dir():
            continue
        for f in sorted(root.rglob("*.md")):
            if f.name == "INDEX.md":
                continue
            rel = f.relative_to(DATA).as_posix()
            if within and within.lower() not in rel.lower():
                continue
            yield f


def source_of(body: str) -> str:
    m = re.search(r"^Source: <([^>]+)>", body, re.M)
    return m.group(1) if m else ""


def doc_title(text: str) -> str:
    return text[2:text.index("\n")].strip() if text.startswith("# ") else ""


# --------------------------------------------------------------------------- search
def stem(w: str) -> str:
    for suf in ("ations", "ation", "ments", "ment", "ings", "ing", "ies", "ied", "ers", "er", "es", "ed", "s"):
        if len(w) - len(suf) >= 4 and w.endswith(suf):
            return w[: -len(suf)]
    return w


def word_rx(w: str) -> str:
    if re.fullmatch(r"[\d.\-]+", w) or len(w) < 4:
        return r"(?<![\w-])" + re.escape(w) + r"(?![\w-])"
    return r"\b" + re.escape(stem(w)) + r"\w*"


def parse_pairs(q: str):
    """Adjacent unquoted query words, matched as a phrase for a proximity bonus."""
    rest = re.sub(r'"[^"]+"', " | ", norm(q)).lower()
    out = []
    for chunk in rest.split("|"):
        words = [w for w in re.findall(r"[a-z0-9][a-z0-9.\-']*[a-z0-9]|[a-z0-9]", chunk) if w not in STOP]
        for a, b in zip(words, words[1:]):
            out.append((f"{a} {b}", re.compile(word_rx(a) + r"\W+(?:\w+\W+)?" + word_rx(b))))
    return out


def parse_query(q: str):
    """Return list of (label, compiled regex). Quoted phrases stay together."""
    q = norm(q)
    terms = []
    for phrase in re.findall(r'"([^"]+)"', q):
        words = [re.escape(w) for w in phrase.lower().split()]
        terms.append((phrase.lower(), re.compile(r"\b" + r"\W+".join(words) + r"\b")))
    rest = re.sub(r'"[^"]+"', " ", q).lower()
    for w in re.findall(r"[a-z0-9][a-z0-9.\-']*[a-z0-9]|[a-z0-9]", rest):
        if w in STOP:
            continue
        terms.append((w, re.compile(word_rx(w))))
    return terms


def search(query: str, scope=None, within=None, limit=15, require_all=False):
    terms = parse_query(query)
    if not terms:
        sys.exit("empty query")
    pairs = parse_pairs(query)
    nt = len(terms)
    allrx = terms + pairs
    hits = []  # (section, counts list, heading/title text)
    df = [0] * len(terms)
    n_sections = 0
    for f in files_for(scope, within):
        text = norm(f.read_text(encoding="utf-8"))
        low = text.lower()
        secs = list(split_sections(text))
        n_sections += len(secs)
        if not secs:
            continue
        starts = [s[2] for s in secs]
        title = doc_title(text).lower()
        counts: dict[int, list[int]] = {}
        for ti, (_, rx) in enumerate(allrx):
            for m in rx.finditer(low):
                i = bisect.bisect_right(starts, m.start()) - 1
                if i < 0:
                    continue
                counts.setdefault(i, [0] * len(allrx))[ti] += 1
        for i, c in counts.items():
            for ti, v in enumerate(c[:nt]):
                if v:
                    df[ti] += 1
            h, line, s, e = secs[i]
            hits.append((Section(h, f, line, s, e), c, title, text))
    if not hits:
        return [], terms
    idf = [math.log(1 + (n_sections - d + 0.5) / (d + 0.5)) for d in df]
    scored = []
    for sec, c, title, text in hits:
        c, pc = c[:nt], c[nt:]
        matched = sum(1 for v in c if v)
        if require_all and matched < len(terms):
            continue
        length = max(sec.end - sec.start, 200)
        heading = sec.heading.lower()
        score = 0.0
        for ti, v in enumerate(c):
            if not v:
                # heading-only matches (e.g. chapter title) still count a little
                if terms[ti][1].search(title):
                    score += 0.4 * idf[ti]
                continue
            tf = v * 1.2 / (v + 1.2 * (0.25 + 0.75 * length / 3000))
            score += idf[ti] * (1 + tf)
            if terms[ti][1].search(heading):
                score += 0.6 * idf[ti]
            elif terms[ti][1].search(title):
                score += 0.4 * idf[ti]
        for pi, v in enumerate(pc):  # adjacent-word (phrase) bonus
            if v:
                a, b = pairs[pi][0].split(" ")
                ia = [idf[k] for k, t in enumerate(terms) if t[0] in (a, b)]
                score += (sum(ia) / max(len(ia), 1)) * (1 + v / (v + 1.0))
        score *= (matched / len(terms)) ** 2  # strongly prefer sections matching every term
        scored.append((score, sec, c, text))
    scored.sort(key=lambda x: -x[0])
    return scored[:limit], terms


def snippet(body: str, terms, width=260) -> str:
    lines = [l for l in body.split("\n")[1:] if l.strip() and not l.startswith(("Source:", "Status:"))]
    flat = re.sub(r"\s+", " ", " ".join(lines))
    low = flat.lower()
    best = None
    for _, rx in terms:
        m = rx.search(low)
        if m and (best is None or m.start() < best):
            best = m.start()
    start = max(0, (best or 0) - 80)
    s = flat[start:start + width]
    return ("..." if start else "") + s + ("..." if start + width < len(flat) else "")


def cmd_search(a):
    results, terms = search(a.query, a.scope, a.within, a.n, a.all)
    if not results:
        print("No matches. Try synonyms, fewer terms, or the statutory/regulatory vocabulary "
              "(see references/search-guide.md).")
        return
    for score, sec, c, text in results:
        body = text[sec.start:sec.end]
        rel = sec.file.relative_to(DATA).as_posix()
        print(f"[{score:5.1f}] {sec.heading}")
        print(f"        {rel}:{sec.line}   {source_of(body)}")
        if not rel.startswith("constitution") and rel.startswith("regs"):
            print(f"        in: {doc_title(text)}")
        print(f"        {snippet(body, terms)}")
        print()
    print("Unofficial research copy - verify at the Source URL; not legal advice.")


# --------------------------------------------------------------------------- citation lookup
ROMAN = {"i": "1", "ii": "2", "iii": "3", "iv": "4", "v": "5", "vi": "6", "vii": "7", "viii": "8", "ix": "9",
         "x": "10", "xi": "11", "xii": "12", "xiii": "13", "xiv": "14", "xv": "15", "xvi": "16", "xvii": "17",
         "xviii": "18", "xix": "19", "xx": "20"}


def find_article(name: str):
    n = re.sub(r"[.,§]", "", norm(name).lower()).replace(" and ", " & ").strip()
    n = re.sub(r"\s+article$", "", n).strip()
    n = re.sub(r"^(md|maryland)\s+(code\s+)?(ann\s+)?", "", n).strip()
    for code, (folder, abbrs) in ARTICLES.items():
        cands = {code, folder, folder.replace("-", " ")} | {re.sub(r"[.,]", "", x) for x in abbrs}
        if n in cands or n.replace("&", "and") in cands:
            return code, folder
    return None


def lookup(cite: str):
    """Resolve a citation to (file, section heading regex, description)."""
    c = norm(cite).strip()
    m = re.search(r"\b(\d{2}[A-Z]?)\.(\d{2})\.(\d{2,4})(?:\.(\d{2}[A-Z]?))?\b", c, re.I)
    if m and ("comar" in c.lower() or re.fullmatch(r"\s*[\d.A-Z]+\s*", c, re.I)):
        t, s, ch, reg = m.groups()
        files = list((DATA / "regs").glob(f"{t.upper()}-*/{t.upper()}.{s}-*/{t.upper()}.{s}.{ch}-*.md"))
        if not files:
            return None, None, f"No COMAR chapter {t}.{s}.{ch} (it may be repealed - grep regs/INDEX.md)"
        if reg:
            return files[0], re.compile(rf"^## COMAR {re.escape(f'{t.upper()}.{s}.{ch}.{reg}')}\b", re.M), ""
        return files[0], None, ""
    low = c.lower()
    if "const" in low or "decl" in low or "rights" in low or low.startswith("art"):
        if "decl" in low or "rights" in low:
            mm = re.search(r"(?:art(?:icle)?\.?\s*)?(\d+[a-z]?)\s*$", low)
            f = DATA / "constitution" / "00-declaration-of-rights.md"
            return f, (re.compile(rf"^## .*Art\. {re.escape(mm.group(1))}$", re.M | re.I) if mm else None), ""
        mm = re.search(r"art(?:icle)?\.?\s*([ivx]+|\d+)(?:-?([a-i]))?\b(?:[,\s]*(?:§|sec(?:tion)?\.?)?\s*(\d+[a-z]?(?:-i)?))?", low)
        if not mm:
            return None, None, "Could not parse constitution citation; try 'Md. Const. art. IV, § 1'"
        art = ROMAN.get(mm.group(1), mm.group(1))
        stem_ = f"{int(art):02d}{mm.group(2) or ''}-"
        files = [f for f in (DATA / "constitution").glob(stem_ + "*.md")]
        if not files:
            return None, None, f"No constitution article {mm.group(1).upper()}"
        sec = mm.group(3)
        return files[0], (re.compile(rf"^## .*§ {re.escape(sec)}$", re.M | re.I) if sec else None), ""
    mm = re.match(r"^(.*?)[\s,§]*(?:§+|sec(?:tion)?\.?)?\s*(\d+[A-Z]?(?:-\d+[A-Z]?){1,2}(?:\.\d+)?)\s*$", c, re.I)
    if not mm:
        return None, None, "Could not parse citation. Examples: 'CR 3-202', 'Real Property § 8-203', 'COMAR 10.09.24.02'"
    art = find_article(mm.group(1))
    if not art:
        return None, None, f"Unknown Code article {mm.group(1)!r}; see statute/INDEX.md"
    code, folder = art
    secnum = mm.group(2).upper()
    title = secnum.split("-")[0].lower()
    f = DATA / "statute" / folder / f"title-{title.zfill(2) if title.isdigit() else title.zfill(3)}.md"
    if not f.exists():
        return None, None, f"No title {title} in {folder}"
    return f, re.compile(rf"^## .*§ {re.escape(secnum)}$", re.M | re.I), ""


def cmd_get(a):
    f, rx, err = lookup(a.citation)
    if err:
        sys.exit(err)
    text = f.read_text(encoding="utf-8")
    rel = f.relative_to(DATA).as_posix()
    if rx is None:
        print(f"# file: {rel}\n")
        print(text if a.full else text[:6000] + ("\n...[truncated; use --full or open the file]" if len(text) > 6000 else ""))
        return
    m = rx.search(text)
    if not m:
        sys.exit(f"Section not found in {rel}. It may be repealed, renumbered, or not yet in effect. "
                 f"Try: grep -n '§ ...' {rel}")
    nxt = text.find("\n## ", m.end())
    print(f"# file: {rel}:{text.count(chr(10), 0, m.start()) + 1}\n")
    print(text[m.start(): nxt if nxt != -1 else len(text)].rstrip())
    print("\n(Unofficial research copy - verify at the Source URL; not legal advice.)")


def cmd_toc(a):
    target = a.target
    m = re.match(r"(?:comar\s*)?(\d{2}[A-Z]?)(?:\.(\d{2}))?$", target.strip(), re.I)
    if m:
        t, s = m.group(1).upper(), m.group(2)
        pat = f"- {t}.{s}." if s else f"- {t}."
        for line in (DATA / "regs" / "INDEX.md").read_text(encoding="utf-8").splitlines():
            if line.startswith(pat):
                print(line)
        return
    art = find_article(target)
    if art:
        files = sorted((DATA / "statute" / art[1]).glob("title-*.md"))
        if a.title:
            files = [f for f in files if f.stem == f"title-{a.title.zfill(2) if a.title.isdigit() else a.title.zfill(3)}".lower()]
    else:
        files = sorted((DATA / "constitution").glob(f"*{target}*.md"))
    if not files:
        sys.exit("Nothing matched. Use an article name/abbreviation (e.g. 'real-property', 'RP') or a COMAR title/subtitle ('26.11').")
    for f in files:
        text = f.read_text(encoding="utf-8")
        print(f"### {f.relative_to(DATA).as_posix()}")
        for h, line, s, e in split_sections(text):
            body = [l for l in text[s:e].split("\n")[1:] if l.strip() and not l.startswith(("Source:", "Status:"))]
            first = re.sub(r"\s+", " ", body[0])[:110] if body else ""
            print(f"{line:6}  {h.split(' § ')[-1] if ' § ' in h else h}: {first}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("search", help="ranked keyword search; results are sections")
    s.add_argument("query", help='words and "quoted phrases"')
    s.add_argument("--scope", choices=SCOPES)
    s.add_argument("--in", dest="within", help="restrict to paths containing this text, e.g. real-property, 'regs/26-'")
    s.add_argument("-n", type=int, default=15)
    s.add_argument("--all", action="store_true", help="require every term to appear in the section")
    s.set_defaults(fn=cmd_search)
    g = sub.add_parser("get", help="print one section by citation")
    g.add_argument("citation")
    g.add_argument("--full", action="store_true", help="when citing a whole chapter/article, print it all")
    g.set_defaults(fn=cmd_get)
    t = sub.add_parser("toc", help="outline of a Code article/title or COMAR title/subtitle")
    t.add_argument("target")
    t.add_argument("title", nargs="?")
    t.set_defaults(fn=cmd_toc)
    a = ap.parse_args(argv)
    a.fn(a)


if __name__ == "__main__":
    import signal
    if hasattr(signal, "SIGPIPE"):
        signal.signal(signal.SIGPIPE, signal.SIG_DFL)
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    main()

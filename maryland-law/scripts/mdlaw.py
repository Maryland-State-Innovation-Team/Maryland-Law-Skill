#!/usr/bin/env python3
"""Search and cite the bundled Maryland law text (Python 3.8+, standard library only).

  mdlaw.py search "security deposit interest" [--scope statute|regs|constitution] [--in real-property] [-n 15]
  mdlaw.py get "RP 8-203(e)(4)"      # pinpoint subsections work; also: "Real Property § 8-203", "COMAR 10.09.24.02",
                                     #       "Md. Const. art. IV, § 1", "Decl. of Rights art. 24"
  mdlaw.py toc real-property 8       # first line of every section in Real Property Title 8
  mdlaw.py toc "COMAR 26.11"         # chapters in a COMAR title/subtitle (with file:line)
  mdlaw.py toc 10.15.03              # regulations in one COMAR chapter
  mdlaw.py toc constitution          # every constitutional provision
  mdlaw.py toc "TP 14-833" [--depth 2]   # outline of one long section's subsections
  mdlaw.py where statute/real-property/title-08.md:470   # grep hit -> "Md. Code, Real Property § 8-203(e)(4)"
  mdlaw.py defs "personal use amount" [--scope statute] [--in criminal-law]
  mdlaw.py get "79 Op. Att'y Gen. 347"   # Attorney General opinions (1993-); also "79 OAG 347, 349"
  mdlaw.py cites "PS 3-104"          # AG opinions / COMAR chapters that cite a section

RESEARCH USE ONLY. This is an unofficial copy of Maryland law (plus Attorney General opinions from 1993
onward, which are advisory, not binding); it is not legal advice and includes no case law. Verify against
the Source URL printed with each hit.
"""
from __future__ import annotations

import argparse
import bisect
import math
import re
import sys
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent
SCOPES = ("constitution", "statute", "regs", "oag_opinions")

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
    "gen": ("environment", ["en", "env", "envir", "envt", "environment", "environmental"]),
    "get": ("estates-and-trusts", ["et", "est & trusts", "estates & trusts", "estates and trusts"]),
    "gfl": ("family-law", ["fl", "fam law", "family law"]),
    "gfi": ("financial-institutions", ["fi", "fin inst", "financial institutions"]),
    "ggp": ("general-provisions", ["gp", "gen provis", "general provisions"]),
    "ghg": ("health-general", ["hg", "health-gen", "health gen", "health - general", "health general"]),
    "gho": ("health-occupations", ["ho", "health occ", "health occupations"]),
    "ghs": ("housing-and-community-development", ["hs", "hcd", "hous & cmty dev", "housing"]),
    "ghu": ("human-services", ["hu", "hum servs", "human services"]),
    "gin": ("insurance", ["in", "ins", "insurance"]),
    "gle": ("labor-and-employment", ["le", "lab & empl", "lab & emp", "labor & employment", "labor"]),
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
    "gtr": ("transportation", ["tr", "transp", "trans", "transportation", "md vehicle law"]),
}

LEN_B0, LEN_B, LEN_AVG = 0.5, 0.5, 6000  # BM25-style length normalization (tuned on evals/)

STOP = set("a an and are as at be by can do does for from has have how i if in is it its may "
           "maryland md of on or that the their there this to under what when where which who "
           "with would should my our your me we you".split())


def norm(s: str) -> str:
    return (s.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
            .replace("–", "-").replace("—", "-"))


# --------------------------------------------------------------------------- loading
class Section:
    __slots__ = ("heading", "file", "start", "end", "context", "text")

    def __init__(self, heading, file, start, end, context, text):
        self.heading, self.file, self.start, self.end = heading, file, start, end
        self.context, self.text = context, text

    @property
    def line(self) -> int:
        return self.text.count("\n", 0, self.start) + 1

    @property
    def body(self) -> str:
        return self.text[self.start:self.end]


def split_sections(text: str):
    """Return [(heading, start, end, context)] for every '## ' section in a Markdown file.

    A section ends at the next '## ' or '# ' line. `context` is the nearest preceding '# ' heading
    (the Code title, constitutional article, or COMAR chapter the section belongs to).
    """
    marks = [(m.start(), m.group(1)) for m in re.finditer(r"^(##?) ", text, re.M)]
    out, context = [], ""
    for i, (pos, level) in enumerate(marks):
        eol = text.find("\n", pos)
        eol = len(text) if eol == -1 else eol
        heading = text[pos + len(level) + 1:eol].strip()
        if level == "#":
            context = heading
            continue
        end = marks[i + 1][0] if i + 1 < len(marks) else len(text)
        out.append((heading, pos, end, context))
    return out


def files_for(scope: str | None, within: str | None):
    scopes = [scope] if scope else SCOPES
    for sc in scopes:
        root = DATA / sc
        if not root.is_dir():
            continue
        for f in sorted(root.rglob("*.md")):
            if f.name in ("INDEX.md", "PENDING.md"):
                continue
            yield f


_CACHE: dict = {}


def _load(f: Path):
    """(normalized text, lowercased text) for a data file; cached for repeated searches in one process."""
    hit = _CACHE.get(f)
    if hit is None:
        text = norm(f.read_text(encoding="utf-8"))
        hit = _CACHE[f] = (text, text.lower())
    return hit


def source_of(body: str) -> str:
    m = re.search(r"^Source: <([^>]+)>", body, re.M)
    return m.group(1) if m else ""


def within_ok(within, f: Path, heading: str, context: str) -> bool:
    """--in matches the file path, the section heading, or its title/chapter heading."""
    if not within:
        return True
    w = norm(within).lower()
    return (w in f.relative_to(DATA).as_posix().lower() or w in heading.lower() or w in context.lower())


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
        text, low = _load(f)
        if within and not (within.lower() in f.relative_to(DATA).as_posix().lower()
                           or norm(within).lower() in low):
            continue
        secs = split_sections(text)
        n_sections += len(secs)
        if not secs:
            continue
        starts = [s[1] for s in secs]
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
            h, st, e, ctx = secs[i]
            if e - st < 0 or not within_ok(within, f, h, ctx):
                continue
            hits.append((Section(h, f, st, e, ctx, text), c, ctx.lower(), text))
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
            tf = v * 1.2 / (v + 1.2 * (LEN_B0 + LEN_B * length / LEN_AVG))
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
        body = sec.body
        rel = sec.file.relative_to(DATA).as_posix()
        first = sec.line
        last = first + body.rstrip("\n").count("\n")
        # best line: most distinct query terms, then earliest
        lines = body.split("\n")
        best_i, best_k = 0, 0
        for i, l in enumerate(lines[1:], 1):
            ll = norm(l).lower()
            k = sum(1 for _, rx in terms if rx.search(ll))
            if k > best_k:
                best_i, best_k = i, k
        is_op = rel.startswith("oag_opinions")  # opinions: pinpoint by page, not subsection
        pin = dict(line_paths(body)).get(best_i, []) if best_i and not is_op else []
        print(f"[{score:5.1f}] {sec.heading}")
        print(f"        {rel}:{first}-{last}   {source_of(body)}")
        if rel.startswith("regs"):
            print(f"        in: {sec.context}")
            if pending_for(sec.heading):
                print(f"        WARNING: chapter amended by {'; '.join(pending_for(sec.heading))} - not reflected here")
        if best_i and is_op:
            pos = sec.start + sum(len(l) + 1 for l in lines[:best_i])
            print(f"        best match: line {first + best_i} -> {op_where(text, sec.heading, pos + 1)}")
            summ = re.search(r"^Summary: (.*)$", body, re.M)
            if summ:
                print(f"        summary: {summ.group(1)[:160]}")
        elif best_i:
            print(f"        best match: line {first + best_i} -> {cite_of(sec.heading, pin)}")
        print(f"        {snippet(body, terms)}")
        print()
    print(footer())


# --------------------------------------------------------------------------- citation lookup
ROMAN = {"i": "1", "ii": "2", "iii": "3", "iv": "4", "v": "5", "vi": "6", "vii": "7", "viii": "8", "ix": "9",
         "x": "10", "xi": "11", "xii": "12", "xiii": "13", "xiv": "14", "xv": "15", "xvi": "16", "xvii": "17",
         "xviii": "18", "xix": "19", "xx": "20"}


def _article_names():
    for code, (folder, abbrs) in ARTICLES.items():
        names = {code, folder, folder.replace("-", " "), folder.replace("-and-", " & ").replace("-", " ")}
        names |= {re.sub(r"[.,]", "", x) for x in abbrs}
        yield code, folder, names


def _clean_article(name: str) -> str:
    n = re.sub(r"[.,§]", "", norm(name).lower()).replace(" and ", " & ").strip()
    n = re.sub(r"\s+article$", "", n).strip()
    n = re.sub(r"^(md|maryland)\s+(code\s+)?(ann(otated)?\s+)?(code\s+)?", "", n).strip()
    return re.sub(r"\s+", " ", n)


def find_article(name: str):
    n = _clean_article(name)
    for code, folder, names in _article_names():
        if n in names or n.replace("&", "and") in names or n.replace(" - ", "-") in names:
            return code, folder
    return None


def suggest_article(name: str) -> str:
    import difflib
    n = _clean_article(name)
    pool = {}
    for code, folder, names in _article_names():
        for x in names:
            pool[x] = folder
    close = difflib.get_close_matches(n, list(pool), n=3, cutoff=0.5)
    return ", ".join(sorted({pool[c] for c in close})) or "see statute/INDEX.md"


TO_ROMAN = {v: k.upper() for k, v in ROMAN.items()}


def title_file(folder: str, title: str) -> Path:
    t = title.lower()
    return DATA / "statute" / folder / f"title-{t.zfill(2) if t.isdigit() else t.zfill(3)}.md"


_PIN = re.compile(r"((?:\([0-9A-Za-z.\-]+\))+)\s*$")


def split_pinpoint(cite: str):
    """'RP 8-203(e)(4)' -> ('RP 8-203', ['e','4']); 'COMAR 10.15.03.06B(7)' -> (..., ['B','7'])."""
    c = norm(cite).strip()
    pins = []
    if OAG_CITE.search(c) or re.search(r"Op(?:inion)?\.?\s*No\.", c, re.I):  # trailing "(1994)" is a year
        return re.sub(r"\s*\(\d{4}\)\s*$", "", c), []
    m = _PIN.search(c)
    if m and re.search(r"\d", c[:m.start()]):
        pins = re.findall(r"\(([^)]+)\)", m.group(1))
        c = c[:m.start()].strip()
    m = re.search(r"(\d{2}[A-Z]?\.\d{2}\.\d{2,4}\.\d{2}(?:-\d)?)([A-Z])$", c)
    if m:  # COMAR letter subsection glued to the regulation number
        pins = [m.group(2)] + pins
        c = c[:m.end(1)]
    return c, pins


OAG_CITE = re.compile(r"\b(\d{2,3})\s+(?:Md\.\s+)?(?:Op(?:s)?\.?\s*Att'?y\.?\s*Gen\.?|OAG)\s+(\d{1,4})"
                      r"(?:\s*,\s*(\d{1,4}))?", re.I)
_OAG_HEAD = re.compile(r"^## (\d+) Op\. Att'y Gen\. (\d+) \((\d{4})\)$", re.M)


def lookup_opinion(vol: int, page: int, pin: int | None):
    """Find the opinion in volume `vol` containing `page` (opinions are cited by first page)."""
    year = vol + 1915  # Volume 1 = 1916
    f = DATA / "oag_opinions" / f"{year}.md"
    if not f.exists():
        return None, None, (f"No file for volume {vol} ({year}). Opinions before 1993 (vols. 1-77) are not "
                            "included; see oag_opinions/INDEX.md.")
    text = f.read_text(encoding="utf-8")
    starts = sorted((int(m.group(2)), m.group(0)) for m in _OAG_HEAD.finditer(text) if int(m.group(1)) == vol)
    target = pin or page
    cand = [h for p0, h in starts if p0 <= target]
    if not cand:
        return None, None, f"No opinion at {vol} Op. Att'y Gen. {page} in {f.name}"
    return f, re.compile("^" + re.escape(cand[-1]) + "$", re.M), ""


def attachment_at(text: str, pos: int):
    """Label of the '### Attachment to ...' block containing `pos`, if any (within the same opinion)."""
    head = None
    for m in _OAG_HEAD.finditer(text, 0, pos):
        head = m
    start = head.start() if head else 0
    att = None
    for m in re.finditer(r"^### Attachment to .*?: (.*)$", text[start:pos], re.M):
        att = m.group(1)
    return att


def op_where(text: str, heading: str, pos: int) -> str:
    """Pinpoint text for a position inside an opinion: page, or attachment label."""
    att = attachment_at(text, pos)
    if att:
        return f"{heading} (attachment: {att})"
    return op_pin(heading, opinion_page_at(text, pos))


def op_pin(heading: str, page) -> str:
    """'110 Op. Att'y Gen. 3 (2025)' + 7 -> '110 Op. Att'y Gen. 3, 7 (2025)' (no pinpoint on the first page)."""
    m = re.match(r"(\d+ Op\. Att'y Gen\. (\d+))( \(\d{4}\))", heading)
    if not m or not page or int(page) == int(m.group(2)):
        return heading
    return f"{m.group(1)}, {page}{m.group(3)}"


def opinion_page_at(text: str, pos: int) -> int | None:
    """Page in effect at character offset `pos` of an opinions file ([*N] markers), never earlier than
    the first page of the opinion containing `pos`."""
    head = None
    for m in _OAG_HEAD.finditer(text, 0, pos):
        head = m
    marks = [m for m in re.finditer(r"\[\*(\d+)\]", text[head.start() if head else 0:pos])]
    if head is None:
        return int(marks[-1].group(1)) if marks else None
    first = int(head.group(2))
    return max(first, int(marks[-1].group(1))) if marks else first


def lookup(cite: str):
    """Resolve a citation to (file, heading regex, error message).

    The regex matches a '## ' section heading, or a '# ' heading for a whole COMAR chapter or
    constitutional article.
    """
    c = norm(cite).strip()
    un = re.search(r"\bOp(?:inion)?\.?\s*No\.?\s*(\d{2})-(\d{3})\b", c, re.I)
    if un:
        yy = int(un.group(1))
        f = DATA / "oag_opinions" / f"{1900 + yy if yy > 50 else 2000 + yy}.md"
        if not f.exists():
            return None, None, f"No unpublished opinion {un.group(1)}-{un.group(2)} (see oag_opinions/INDEX.md)"
        return f, re.compile(rf"^## Md\. Att'y Gen\. Op\. No\. {un.group(1)}-{un.group(2)} .*$", re.M), ""
    op = OAG_CITE.search(c)
    if op:
        return lookup_opinion(int(op.group(1)), int(op.group(2)), int(op.group(3)) if op.group(3) else None)
    m = re.search(r"\b(\d{2}[A-Z]?)\.(\d{2})\.(\d{2,4})(?:\.(\d{2}(?:-\d)?))?\b", c, re.I)
    if m and ("comar" in c.lower() or re.fullmatch(r"\s*[\d.A-Z]+\s*", c, re.I)):
        t, s, ch, reg = m.groups()
        t = t.upper()
        files = list((DATA / "regs").glob(f"{t}-*/{t}.{s}-*/{t}.{s}.{ch}-*.md"))
        if not files:
            return None, None, (f"No file for COMAR {t}.{s}.{ch}; it may be repealed or vacant - "
                                f"grep '^- {t}.{s}.{ch} ' regs/INDEX.md")
        if reg:
            return files[0], re.compile(rf"^## COMAR {re.escape(f'{t}.{s}.{ch}.{reg.upper()}')}(?![\d-])", re.M), ""
        return files[0], re.compile(rf"^# COMAR {re.escape(f'{t}.{s}.{ch}')}\b", re.M), ""
    low = c.lower()
    if "const" in low or "decl" in low or "rights" in low or low.startswith("art"):
        if "decl" in low or "rights" in low:
            f = DATA / "constitution" / "00-declaration-of-rights.md"
            mm = re.search(r"(?:art(?:icle)?\.?\s*)?(\d+[a-z]?)\s*$", low)
            if not mm:
                return f, re.compile(r"^# Maryland Constitution - Declaration of Rights", re.M), ""
            return f, re.compile(rf"^## Md\. Const\., Declaration of Rights, Art\. {re.escape(mm.group(1))}$", re.M | re.I), ""
        mm = re.search(r"art(?:icle)?\.?\s*([ivx]+|\d+)(?:-?([a-i]))?\b(?:[,\s]*(?:§|sec(?:tion)?\.?)?\s*(\d+[a-z]?(?:-i)?))?", low)
        if not mm:
            return None, None, "Could not parse constitution citation; try 'Md. Const. art. IV, § 1'"
        num = ROMAN.get(mm.group(1), mm.group(1))
        roman = TO_ROMAN.get(num)
        if not roman:
            return None, None, f"No constitution article {mm.group(1).upper()}"
        art = roman + (f"-{mm.group(2).upper()}" if mm.group(2) else "")
        files = list((DATA / "constitution").glob(f"{int(num):02d}{(mm.group(2) or '').lower()}-*.md"))
        if not files:
            return None, None, f"No constitution article {art}"
        f = files[0]
        if mm.group(3):
            return f, re.compile(rf"^## Md\. Const\., Art\. {re.escape(art)}, § {re.escape(mm.group(3))}$", re.M | re.I), ""
        return f, re.compile(rf"^# Maryland Constitution - Article {re.escape(art)} - ", re.M), ""
    mm = re.match(r"^(.*?)[\s,§]*(?:§+|sec(?:tion)?\.?)?\s*(\d+[A-Z]?(?:\.\d+)?(?:-\d+[A-Z]?(?:\.\d+)?){1,2})\s*$", c, re.I)
    if not mm:
        return None, None, "Could not parse citation. Examples: 'CR 3-202', 'Real Property § 8-203', 'COMAR 10.09.24.02'"
    art = find_article(mm.group(1))
    if not art:
        return None, None, (f"Unknown Code article {mm.group(1)!r}. Did you mean: {suggest_article(mm.group(1))}? "
                            "Abbreviations are listed in statute/INDEX.md.")
    secnum = mm.group(2).upper()
    f = title_file(art[1], secnum.split("-")[0])
    if not f.exists():
        return None, None, f"No Title {secnum.split('-')[0]} in {art[1]} (see statute/INDEX.md)"
    return f, re.compile(rf"^## Md\. Code, .* § {re.escape(secnum)}$", re.M | re.I), ""


def extract(text: str, m) -> str:
    """Text from a heading match to the next heading of the same or higher level."""
    level = len(text[m.start():m.start() + 3]) - len(text[m.start():m.start() + 3].lstrip("#"))
    stop = re.compile(r"^#{1,%d} " % level, re.M)
    nxt = stop.search(text, m.end())
    return text[m.start(): nxt.start() if nxt else len(text)].rstrip()


_MARK = re.compile(r"(\([0-9A-Za-z.\-]+\)|[A-Z]{1,2}\.|\d{1,2}\.)\s+")


def line_paths(section_text: str):
    """Yield (line_index, path) for each line of a section.

    path is a list of designators as written, e.g. ['(e)', '(4)'] or ['B.', '(7)', '(a)', '1.'].
    Nesting comes from 2-space indentation; several markers on one line ("(a) (1) In this...")
    open several levels. A '### Version:' line (another version of the section) resets the path.
    """
    stack: list = []  # [(depth, marker)]
    for i, line in enumerate(section_text.split("\n")):
        if line.startswith("### "):
            stack = []
            yield i, []
            continue
        if i < 1 or not line.strip() or line.startswith(("Source:", "Status:", "History:", "Authority:")):
            yield i, [m for _, m in stack]
            continue
        depth = (len(line) - len(line.lstrip(" "))) // 2
        rest = line.lstrip(" ")
        marks = []
        while True:
            m = _MARK.match(rest)
            if not m:
                break
            marks.append(m.group(1))
            rest = rest[m.end():]
        if marks:
            stack = [(d, mk) for d, mk in stack if d < depth]
            for k, mk in enumerate(marks):
                stack.append((depth + k, mk))
        yield i, [m for _, m in stack]


def fmt_path(heading: str, path: list) -> str:
    """['(e)', '(4)'] -> '(e)(4)'; ['B.', '(7)'] -> 'B(7)'; ['(iv)', '1.'] -> '(iv)1'."""
    return "".join(p if p.startswith("(") else p.rstrip(".") for p in path)


def _norm_pin(p: str) -> str:
    return p.strip("().").lower()


def cite_of(heading: str, path: list) -> str:
    """Pinpoint citation text for a section heading plus subsection path."""
    h = re.sub(r" - .*$", "", heading) if heading.startswith("COMAR") else heading
    return h + fmt_path(heading, path)


def section_at(text: str, line_no: int):
    """Find the '## ' section containing 1-based line_no -> (heading, start, end, line_index_in_section)."""
    pos = 0
    for _ in range(line_no - 1):
        pos = text.find("\n", pos) + 1
        if pos == 0:
            return None
    for h, st, e, ctx in split_sections(text):
        if st <= pos < e:
            return h, st, e, text.count("\n", st, pos)
    return None


def _version() -> str:
    try:
        m = re.search(r'data-version:\s*"?([^"\n]+)', (DATA / "SKILL.md").read_text(encoding="utf-8"))
        return m.group(1).strip() if m else "unknown"
    except OSError:
        return "unknown"


_PENDING = None


def pending_for(cite: str) -> list:
    """Maryland Register issues (from regs/PENDING.md) that amend the COMAR chapter of `cite`."""
    global _PENDING
    if _PENDING is None:
        _PENDING = {}
        p = DATA / "regs" / "PENDING.md"
        if p.exists():
            block = re.search(r"```\n(.*?)```", p.read_text(encoding="utf-8"), re.S)
            for line in (block.group(1).splitlines() if block else []):
                parts = line.split()
                if len(parts) == 3:
                    _PENDING.setdefault(parts[0], []).append(f"Md. R. {parts[1]} (effective {parts[2]})")
    m = re.search(r"(\d{2}[A-Z]?\.\d{2}\.\d{2,4})", cite)
    return _PENDING.get(m.group(1), []) if m else []


def pending_warning(cite: str) -> str:
    hits = pending_for(cite)
    if not hits:
        return ""
    return ("[WARNING: this COMAR chapter is amended by " + "; ".join(hits) + ", which is NOT reflected in this "
            "copy. Check https://regs.maryland.gov/ and the Register issue before relying on it. See regs/PENDING.md.]")


def footer() -> str:
    return (f"(Data version {_version()}. Unofficial research copy - verify at the Source URL; not legal advice; "
            "no case law included.)")


def cmd_get(a):
    cite, pins = split_pinpoint(a.citation)
    f, rx, err = lookup(cite)
    if err:
        sys.exit(err)
    text = f.read_text(encoding="utf-8")
    rel = f.relative_to(DATA).as_posix()
    m = rx.search(text)
    op = OAG_CITE.search(norm(cite))
    if m and getattr(a, "conclusion", False):
        out = extract(text, m)
        paras = out.split("\n\n")
        idx = [i for i, p_ in enumerate(paras)
               if re.match(r"(?:\[\*\d+\]\s*)?(?:[IVX]+\.?\s+)?Conclusions?\b\.?(?:\s|$)", p_.strip())]
        start = idx[-1] if idx else max(0, len(paras) - 4)
        head = [p_ for p_ in paras[:4] if p_.startswith(("## ", "Source:", "Summary:", "Date:"))]
        first = text.count("\n", 0, m.start()) + 1
        print(f"# file: {rel}:{first}  ({'Conclusion section' if idx else 'last paragraphs (no Conclusion heading found)'})\n")
        print("\n\n".join(head + paras[start:]).rstrip())
        print("\n" + footer())
        return
    if m and op and op.group(3):
        out = extract(text, m)
        pin = int(op.group(3))
        a_ = out.find(f"[*{pin}]")
        if a_ == -1 and pin == int(op.group(2)):
            a_ = 0
        if a_ == -1:
            sys.exit(f"Page {pin} not found in {out.splitlines()[0][3:]}.")
        b_ = out.find(f"[*{pin + 1}]", a_)
        head = [l for l in out.split("\n")[:8] if l.startswith(("## ", "Source:", "Summary:", "Date:"))]
        first = text.count("\n", 0, m.start()) + 1
        print(f"# file: {rel}:{first + out.count(chr(10), 0, a_)}  (page {pin} of {head[0][3:]})\n")
        print("\n".join(head) + "\n\n" + out[a_: b_ if b_ != -1 else len(out)].rstrip())
        print("\n" + footer())
        return
    if not m:
        sys.exit(f"Not found in {rel}. It may be repealed, renumbered, or not yet in effect "
                 f"(for COMAR check regs/INDEX.md; for statutes try: grep -n '§ {cite.split()[-1]}' {rel}).")
    out = extract(text, m)
    start, end = m.start(), m.start() + len(out)
    first = text.count("\n", 0, start) + 1
    last = first + out.count("\n")
    is_group = out.startswith("# ")
    if pins and not is_group:
        lines = out.split("\n")
        want = [_norm_pin(p) for p in pins]
        cur_end = next((i for i, l in enumerate(lines) if l.startswith("### Version")), len(lines))
        keep = [i for i, p in line_paths(out) if i < cur_end and [_norm_pin(x) for x in p[:len(want)]] == want]
        if not keep:
            sys.exit(f"Subsection {''.join('(' + p + ')' for p in pins)} not found in {lines[0][3:]} ({rel}:{first}-{last}).")
        head = [l for l in lines[:6] if l.startswith(("## ", "Source:", "Status:"))]
        pin_txt = fmt_path(lines[0][3:], dict(line_paths(out))[keep[0]][:len(want)])
        w = pending_warning(lines[0])
        if w:
            print(w + "\n")
        print(f"# file: {rel}:{first + keep[0]}-{first + keep[-1]}  (subsection {pin_txt}"
              f" of {lines[0][3:]}, lines {first}-{last})\n")
        print("\n".join(head) + "\n\n" + "\n".join(lines[keep[0]:keep[-1] + 1]).rstrip())
        if cur_end < len(lines):
            print("\n[Note: this section also has another version (see '### Version:' in the full section); "
                  "the subsection above is from the current version.]")
        print("\n" + footer())
        return
    note = ""
    if is_group and len(out) > 20000 and not a.full:
        out = out[:20000]
        note = (f"[TRUNCATED: this {'chapter' if 'COMAR' in out[:20] else 'article'} is {last - first + 1} lines; "
                f"showing the first 20,000 characters. Use --full, `toc`, or get one regulation/section.]\n")
    print(f"# file: {rel}:{first}-{last}\n")
    w = pending_warning(out.split("\n", 1)[0])
    if w:
        print(w + "\n")
    if note:
        print(note)
    print(out)
    nv = out.count("\n### Version:")
    if nv and not is_group:
        print(f"\n[Note: this section contains {nv + 1} versions; the first is the one marked by its Status line, "
              "each later one starts with '### Version:' and its effective date.]")
    print("\n" + footer())


def show_rel(f: Path) -> str:
    try:
        return f.relative_to(DATA).as_posix()
    except ValueError:
        return str(f)


def cmd_cites(a):
    """Opinions (and COMAR chapters) that cite a Code section or COMAR provision."""
    cite, _ = split_pinpoint(a.citation)
    m = re.search(r"(\d{2}[A-Z]?\.\d{2}\.\d{2,4}(?:\.\d{2})?)", cite)
    if m and "comar" in cite.lower() or (m and re.fullmatch(r"[\d.A-Z]+", cite.strip())):
        needle = re.compile(r"(?<![\d.])" + re.escape(m.group(1)) + r"(?![\d])")
        near = None
    else:
        mm = re.match(r"^(.*?)[\s,§]*(?:§+|sec(?:tion)?\.?)?\s*(\d+[A-Z]?(?:\.\d+)?(?:-\d+[A-Z]?(?:\.\d+)?){1,2})\s*$", cite, re.I)
        art = find_article(mm.group(1)) if mm else None
        if not art:
            sys.exit("Give a Code section with its article (e.g. 'RP 8-203') or a COMAR citation.")
        needle = re.compile(r"(?<![\w.-])" + re.escape(mm.group(2)) + r"(?![\w-]|\.\d)", re.I)
        names = [n for c, folder, ns in _article_names() if c == art[0] for n in ns if len(n) >= 2]
        names += [art[1].replace("-", " ")]
        near = re.compile(r"\b(" + "|".join(re.escape(n).replace(r"\ ", r"[\s-]+") for n in sorted(set(names), key=len, reverse=True)) + r")\b", re.I)
    scopes = [a.scope] if a.scope else ["oag_opinions", "regs"]
    n = 0
    for sc in scopes:
        for f in sorted((DATA / sc).rglob("*.md"), reverse=(sc == "oag_opinions")):
            if f.name in ("INDEX.md", "PENDING.md"):
                continue
            text, low = _load(f)
            if not needle.search(text):
                continue
            secs = split_sections(text)
            starts = [x[1] for x in secs]
            hits = {}
            for mt in needle.finditer(text):
                if near is not None:
                    win = text[max(0, mt.start() - 160): mt.end() + 120]
                    if not near.search(win):
                        continue
                i = bisect.bisect_right(starts, mt.start()) - 1
                if i < 0:
                    continue
                hits.setdefault(i, mt.start())
            for i, pos in hits.items():
                h = secs[i][0]
                where = h
                if sc == "oag_opinions":
                    pg = None
                    mh = re.match(r"(\d+ Op\. Att'y Gen\. \d+)( \(\d{4}\))", h)
                    where = op_where(text, h, pos)
                    summ = re.search(r"^Summary: (.*)$", text[secs[i][1]:secs[i][2]], re.M)
                else:
                    summ = None
                print(f"{where}   {show_rel(f)}:{text.count(chr(10), 0, pos) + 1}")
                if summ:
                    print(f"    {summ.group(1)[:200]}")
                n += 1
                if n >= a.n:
                    print(f"[stopped after {a.n}; use -n or --scope]")
                    print(footer())
                    return
    if not n:
        print("No citing opinions/regulations found (older opinions may cite pre-1957 Code articles, "
              "e.g. 'Article 27' for criminal law - try search).")
    print(footer())


def cmd_where(a):
    m = re.match(r"^(.*?):(\d+)(?::.*)?$", a.location.strip())
    if not m:
        sys.exit("Usage: mdlaw.py where FILE:LINE   (e.g. the 'file:line' printed by grep -n)")
    f = Path(m.group(1))
    if not f.is_absolute():
        f = (DATA / f) if (DATA / f).exists() else f.resolve()
    if not f.exists():
        sys.exit(f"No such file: {f}")
    text = f.read_text(encoding="utf-8")
    hit = section_at(text, int(m.group(2)))
    if not hit:
        sys.exit("That line is not inside a section (it may be a chapter/title header).")
    h, st, e, idx = hit
    body = text[st:e]
    if "Att'y Gen." in h and h.startswith(tuple("0123456789")):
        line_start = st + sum(len(l) + 1 for l in body.split("\n")[:idx])
        print(f"Citation: {op_where(text, h, line_start + 400 if idx == 0 else line_start + 1)}")
        print(f"Opinion:  {h}   ({show_rel(f)}:{text.count(chr(10), 0, st) + 1})")
        print(f"Source:   {source_of(body)}")
        print(f"Line:     {body.split(chr(10))[idx].strip()[:300]}")
        return
    path = dict(line_paths(body)).get(idx, [])
    line = body.split("\n")[idx].strip()
    print(f"Citation: {cite_of(h, path)}")
    print(f"Section:  {h}   ({f.relative_to(DATA).as_posix() if str(f).startswith(str(DATA)) else f}:"
          f"{text.count(chr(10), 0, st) + 1}-{text.count(chr(10), 0, e)})")
    print(f"Source:   {source_of(body)}")
    print(f"Line:     {line[:300]}{'...' if len(line) > 300 else ''}")


def cmd_defs(a):
    term = norm(a.term).strip().strip('"')
    t = re.escape(term).replace(r"\ ", r"\s+")
    rx = re.compile(r'"' + t + r's?"(?:\s*(?:,|and|or)\s*"[^"]+")*\s+(means?|has the meaning|have the meanings?|includes?|does not include)', re.I)
    rx2 = re.compile(r'"[^"\n]+"(?:\s*(?:,|and|or)\s*)"' + t + r's?"\s+(means?|has the meaning|includes?)', re.I)
    n = 0
    for f in files_for(a.scope, None):
        rel = f.relative_to(DATA).as_posix()
        if a.within and a.within.lower() not in rel.lower():
            continue
        text = f.read_text(encoding="utf-8")
        if not (rx.search(text) or rx2.search(text)):
            continue
        secs = split_sections(text)
        starts = [x[1] for x in secs]
        found = sorted(list(rx.finditer(text)) + list(rx2.finditer(text)), key=lambda m: m.start())
        for m in found:
            i = bisect.bisect_right(starts, m.start()) - 1
            if i < 0:
                continue
            h, st, e, ctx = secs[i]
            body = text[st:e]
            idx = body.count("\n", 0, m.start() - st)
            path = dict(line_paths(body)).get(idx, [])
            blines = body.split("\n")
            raw = blines[idx]
            line = raw.strip()
            print(f"{cite_of(h, path)}   {rel}:{text.count(chr(10), 0, m.start()) + 1}")
            print(f"    {line[:400]}{'...' if len(line) > 400 else ''}")
            if line.endswith(":"):  # list-style definition: show its items
                ind = len(raw) - len(raw.lstrip(" "))
                shown = 0
                for nxt in blines[idx + 1:]:
                    if not nxt.strip():
                        continue
                    if len(nxt) - len(nxt.lstrip(" ")) <= ind or shown >= 12:
                        break
                    print(f"    {nxt.rstrip()[:300]}")
                    shown += 1
            n += 1
            if n >= a.n:
                print(f"[stopped after {a.n}; narrow with --in or --scope]")
                return
    if not n:
        print(f'No definition of "{term}" found. Try a shorter/singular form, or grep -rn -i "{term}" statute/ regs/.')


def first_line(body: str) -> str:
    lines = [l for l in body.split("\n")[1:] if l.strip() and not l.startswith(("Source:", "Status:"))]
    return re.sub(r"\s+", " ", lines[0])[:110] if lines else ""


def cmd_toc(a):
    target = a.target.strip()
    if re.search(r"\d+[A-Z]?(?:\.\d+)?-\d", target) or re.search(r"\d{2}[A-Z]?\.\d{2}\.\d{2,4}\.\d{2}", target):
        f, rx, err = lookup(split_pinpoint(target)[0])  # a single section/regulation: outline it
        if not err and rx is not None and rx.pattern.startswith("^## "):
            text = f.read_text(encoding="utf-8")
            m = rx.search(text)
            if m:
                body = extract(text, m)
                base = text.count("\n", 0, m.start()) + 1
                blines = body.split("\n")
                print(f"### {f.relative_to(DATA).as_posix()}:{base}-{base + len(blines) - 1}  {blines[0][3:]}")
                prev = None
                for i, path in line_paths(body):
                    l = blines[i]
                    if l.startswith("### "):
                        print(f"{base + i:7}  {l[4:]}")
                        prev = None
                    elif path and path[:a.depth] != prev and _MARK.match(l.lstrip(" ")):
                        print(f"{base + i:7}  {fmt_path(blines[0], path[:a.depth]):12} {l.strip()[:100]}")
                        prev = path[:a.depth]
                return
    m = re.match(r"(?:comar\s*)?(\d{2}[A-Z]?)(?:\.(\d{2}))?(?:\.(\d{2,4}))?$", target, re.I)
    if m and m.group(3):  # a single chapter: list its regulations
        f, rx, err = lookup(f"COMAR {target}")
        if err:
            sys.exit(err)
        text = f.read_text(encoding="utf-8")
        mm = rx.search(text)
        if not mm:
            sys.exit("Chapter not found (see regs/INDEX.md)")
        chap = extract(text, mm)
        base = text.count("\n", 0, mm.start()) + 1
        print(f"### {f.relative_to(DATA).as_posix()}  {chap.splitlines()[0][2:]}")
        for h, s, e, ctx in split_sections(chap):
            print(f"{base + chap.count(chr(10), 0, s):7}  {h}")
        return
    if m:
        t, s = m.group(1).upper(), m.group(2)
        pat = f"- {t}.{s}." if s else f"- {t}."
        for line in (DATA / "regs" / "INDEX.md").read_text(encoding="utf-8").splitlines():
            if line.startswith(pat):
                print(line)
        return
    if target.lower() in ("constitution", "const", "md const"):
        files = sorted((DATA / "constitution").glob("[0-9]*.md"))
        prefix = None
    else:
        art = find_article(target)
        if not art:
            sys.exit("Nothing matched. Use an article name/abbreviation (e.g. 'real-property', 'RP'), "
                     "'constitution', or a COMAR title/subtitle/chapter ('26.11', '10.15.03').")
        if a.title:
            files = [title_file(art[1], a.title)]
            if not files[0].exists():
                sys.exit(f"No Title {a.title} in {art[1]} (see statute/INDEX.md)")
        else:
            files = sorted((DATA / "statute" / art[1]).glob("title-*.md"))
        prefix = None
    for f in files:
        text = f.read_text(encoding="utf-8")
        print(f"### {f.relative_to(DATA).as_posix()}")
        pos_prev, line = 0, 1
        for h, s_, e, ctx in split_sections(text):
            line += text.count("\n", pos_prev, s_)
            pos_prev = s_
            num = h.split(" § ")[-1] if " § " in h else h
            print(f"{line:7}  {num}: {first_line(text[s_:e])}")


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
    g.add_argument("--full", action="store_true", help="when getting a whole COMAR chapter/article, print it all")
    g.add_argument("--conclusion", action="store_true", help="AG opinions: print the summary and the Conclusion section")
    g.set_defaults(fn=cmd_get)
    t = sub.add_parser("toc", help="outline of a Code article/title or COMAR title/subtitle")
    t.add_argument("target")
    t.add_argument("title", nargs="?")
    t.add_argument("--depth", type=int, default=1, help="for a single section: subsection levels to show")
    t.set_defaults(fn=cmd_toc)
    w = sub.add_parser("where", help="turn a grep hit FILE:LINE into a pinpoint citation + Source URL")
    w.add_argument("location")
    w.set_defaults(fn=cmd_where)
    d = sub.add_parser("defs", help='find where a term is defined ("X" means ...)')
    d.add_argument("term")
    d.add_argument("--scope", choices=SCOPES)
    d.add_argument("--in", dest="within", help="restrict to paths containing this text")
    d.add_argument("-n", type=int, default=20)
    d.set_defaults(fn=cmd_defs)
    c = sub.add_parser("cites", help="AG opinions (and COMAR chapters) citing a Code section or COMAR provision")
    c.add_argument("citation")
    c.add_argument("--scope", choices=("oag_opinions", "regs"))
    c.add_argument("-n", type=int, default=25)
    c.set_defaults(fn=cmd_cites)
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

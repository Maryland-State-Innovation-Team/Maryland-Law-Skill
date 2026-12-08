#!/usr/bin/env python3
"""Convert the cached MGA HTML (sources/mgaleg, see fetch_statutes.py) into
Markdown under maryland-law/statute/ and maryland-law/constitution/.

statute/<article-slug>.md            one file per Code article; "# ... - Title N" separators, one "##" per section
constitution/maryland-constitution.md  all articles; "# Maryland Constitution - ..." separators
"""
from __future__ import annotations

import datetime as dt
import html
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import normalize_text, slugify  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "sources" / "mgaleg"
SKILL = ROOT / "maryland-law"

CONST_FILE = "maryland-constitution.md"
SECTION_URL = "https://mgaleg.maryland.gov/mgawebsite/Laws/StatuteText?article={a}&section={s}&enactments=false"

# Conventional (Bluebook-style) abbreviations for Md. Code articles.
ABBREV = {
    "gag": "Agric.", "gab": "Alc. Bev. & Cannabis", "gbo": "Bus. Occ. & Prof.",
    "gbr": "Bus. Reg.", "gcl": "Com. Law", "gca": "Corps. & Ass'ns",
    "gcs": "Corr. Servs.", "gcj": "Cts. & Jud. Proc.", "gcr": "Crim. Law",
    "gcp": "Crim. Proc.", "gec": "Econ. Dev.", "ged": "Educ.", "gel": "Elec. Law",
    "gen": "Envir.", "get": "Est. & Trusts", "gfl": "Fam. Law", "gfi": "Fin. Inst.",
    "ggp": "Gen. Provis.", "ghg": "Health-Gen.", "gho": "Health Occ.",
    "ghs": "Hous. & Cmty. Dev.", "ghu": "Hum. Servs.", "gin": "Ins.",
    "gle": "Lab. & Empl.", "glu": "Land Use", "glg": "Local Gov't",
    "gnr": "Nat. Res.", "gps": "Pub. Safety", "gpu": "Pub. Util.",
    "grp": "Real Prop.", "gsf": "State Fin. & Proc.", "gsg": "State Gov't",
    "gsp": "State Pers. & Pens.", "gtg": "Tax-Gen.", "gtp": "Tax-Prop.",
    "gtr": "Transp.",
}

# Two-letter forms used by Maryland courts and agencies ("CR § 3-202").
SHORT = {"gag": "AG", "gab": "AB", "gbo": "BOP", "gbr": "BR", "gcl": "CL", "gca": "CA", "gcs": "CS",
         "gcj": "CJ", "gcr": "CR", "gcp": "CP", "gec": "EC", "ged": "ED", "gel": "EL", "gen": "EN",
         "get": "ET", "gfl": "FL", "gfi": "FI", "ggp": "GP", "ghg": "HG", "gho": "HO", "ghs": "HS",
         "ghu": "HU", "gin": "IN", "gle": "LE", "glu": "LU", "glg": "LG", "gnr": "NR", "gps": "PS",
         "gpu": "PUA", "grp": "RP", "gsf": "SFP", "gsg": "SG", "gsp": "SPP", "gtg": "TG", "gtp": "TP",
         "gtr": "TR"}

_NAV = re.compile(r'<div class="row"><div class="btn-group".*?</div></div>', re.S)
_TITLE = re.compile(r'<div style="text-align: center;">.*?</div>', re.S)
_SECNUM = re.compile(r"^§\s*(?:Article\s+)?([0-9A-Za-z.\-]+)\.?\s*(.*)$")


def parse_fragment(fragment: str) -> list[tuple[int, str]]:
    """Parse one cached StatuteText fragment into [(indent_level, text)].

    The first item is the section-number line (e.g. "§ 1-101." plus any
    status such as "IN EFFECT"). Indentation comes from leading &nbsp; runs
    (4 per level on the MGA site).
    """
    s = _NAV.sub("", fragment)
    s = _TITLE.sub("", s)
    s = re.sub(r"</?html>", "", s)
    s = re.sub(r"<br\s*/?>", "\n", s, flags=re.I)
    s = re.sub(r"<(?!/?(?:sup|sub)\b)[^>]+>", "", s)  # keep nothing but text
    s = re.sub(r"<sup>(.*?)</sup>", r"^\1", s)
    s = re.sub(r"<sub>(.*?)</sub>", r"_\1", s)
    out: list[tuple[int, str]] = []
    for raw in s.split("\n"):
        raw = raw.replace("&nbsp;", " ")
        raw = html.unescape(raw)
        stripped = raw.lstrip("  ")
        if not stripped.strip():
            continue
        lead = raw[: len(raw) - len(stripped)]
        level = lead.count(" ") // 4
        out.append((level, normalize_text(stripped)))
    return out


def section_body(lines: list[tuple[int, str]]) -> tuple[str, str, list[str]]:
    """Return (section number, status note, body lines with 2-space nesting)."""
    if not lines:
        return "", "", []
    first = lines[0][1]
    m = _SECNUM.match(first)
    num, status, rest = (m.group(1).rstrip("."), m.group(2).strip(), lines[1:]) if m else ("", "", lines)
    body = [("  " * max(lvl - 1, 0)) + txt for lvl, txt in rest]
    return num, status, body


def title_of(section: str) -> str:
    """'3-202' -> '3', '1-1A-01' -> '1', '10A-101' -> '10A'."""
    return section.split("-")[0]


def title_sort_key(t: str):
    m = re.match(r"(\d+)(.*)", t)
    return (int(m.group(1)), m.group(2)) if m else (10**6, t)


ROMAN = {
    "0": "Declaration of Rights", "1": "I", "2": "II", "2a": "II-A", "3": "III", "4": "IV", "5": "V",
    "6": "VI", "7": "VII", "8": "VIII", "9": "IX", "10": "X", "11": "XI", "12": "XII", "13": "XIII",
    "14": "XIV", "15": "XV", "16": "XVI", "16a": "XVI-A", "17": "XVII", "17a": "XVII-A", "18": "XVIII",
    "19": "XIX", "20": "XX",
}


def const_article(code: str, label: str) -> tuple[str, str, str]:
    """Return (roman numeral or 'Declaration of Rights', heading, file stem)."""
    n = code[1:].lower()
    if n == "0":
        return "Declaration of Rights", "Declaration of Rights", "00-declaration-of-rights"
    m = re.match(r"(\d+)([a-z]?)$", n)
    roman = ROMAN.get(n) or (ROMAN[m.group(1)] + ("-" + m.group(2).upper() if m.group(2) else ""))
    name = label.split(" - ", 1)[1] if " - " in label else label
    stem = f"{int(m.group(1)):02d}{m.group(2)}-article-{roman.lower()}-{slugify(name)}"
    return roman, f"Article {roman} - {name}", stem


def render_section(heading: str, url: str, status: str, body: list[str]) -> str:
    parts = [f"## {heading}", "", f"Source: <{url}>"]
    if status:
        parts += ["", f"Status: {status}"]
    parts += [""] + [l + "\n" for l in body]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(parts)).rstrip() + "\n\n"


def main() -> int:
    articles = json.loads((CACHE / "_articles.json").read_text(encoding="utf-8"))
    for sub in ("statute", "constitution"):
        shutil.rmtree(SKILL / sub, ignore_errors=True)
        (SKILL / sub).mkdir(parents=True)

    statute_index = []
    const_index = []
    const_parts = []
    problems = 0
    for code, label in articles:
        d = CACHE / code
        secs = json.loads((d / "_sections.json").read_text(encoding="utf-8"))
        is_const = code.startswith("c")
        rendered: dict[str, list[str]] = {}
        for sec in secs:
            f = d / (re.sub(r"[^A-Za-z0-9.\-]", "_", sec) + ".html")
            if not f.exists():
                print(f"missing cache: {code} {sec}", file=sys.stderr)
                problems += 1
                continue
            frag = f.read_text(encoding="utf-8")
            if "File Not Found" in frag:
                num, status, body = sec, "TEXT NOT AVAILABLE", [
                    "[The MGA website returned 'File Not Found' for this section when this copy was built. "
                    "Check the source URL for the current text.]"]
                print(f"no text on MGA site: {code} {sec}", file=sys.stderr)
            else:
                num, status, body = section_body(parse_fragment(frag))
            if normalize_text(num) != normalize_text(sec):
                print(f"section number mismatch {code} {sec!r} vs {num!r}", file=sys.stderr)
            url = SECTION_URL.format(a=code, s=sec)
            if is_const:
                roman, _, _ = const_article(code, label)
                heading = (f"Md. Const., Declaration of Rights, Art. {sec}" if code == "c0"
                           else f"Md. Const., Art. {roman}, § {sec}")
                key = "all"
            else:
                heading = f"Md. Code, {label} § {sec}"
                key = title_of(sec)
            rendered.setdefault(key, []).append(render_section(heading, url, status, body))

        if is_const:
            roman, title, stem = const_article(code, label)
            const_parts.append((code, title, len(secs),
                                f"# Maryland Constitution - {title}\n\n"
                                f"Article code `{code}` on mgaleg.maryland.gov.\n\n" + "".join(rendered.get("all", []))))
        else:
            fname = slugify(label) + ".md"
            out = [f"# Md. Code, {label}\n\n"
                   f"Source: Maryland General Assembly, <https://mgaleg.maryland.gov/mgawebsite/Laws/Statutes> "
                   f"(article code `{code}`). Unofficial copy for research only; not legal advice. "
                   f"Sections are grouped by title; each title starts with a `# Md. Code, {label} - Title N` line.\n\n"]
            title_lines = []
            line = sum(x.count("\n") for x in out) + 1
            for t in sorted(rendered, key=title_sort_key):
                block = f"# Md. Code, {label} - Title {t}\n\n" + "".join(rendered[t])
                title_lines.append((t, line))
                out.append(block)
                line += block.count("\n")
            (SKILL / "statute" / fname).write_text("".join(out), encoding="utf-8")
            statute_index.append((code, label, fname, len(secs), title_lines))

    # Constitution: one file, Declaration of Rights first, then Articles I-XX
    out = ["# Constitution of Maryland\n\n"
           "Source: Maryland General Assembly, <https://mgaleg.maryland.gov/mgawebsite/Laws/Statutes> "
           "(article codes `c0`-`c20`). Unofficial copy for research only; not legal advice. "
           "Each article starts with a `# Maryland Constitution - ...` line.\n\n"]
    line = out[0].count("\n") + 1
    for code, title, n, block in const_parts:
        const_index.append((code, title, line, n))
        out.append(block)
        line += block.count("\n")
    (SKILL / "constitution" / CONST_FILE).write_text("".join(out), encoding="utf-8")

    write_indexes(statute_index, const_index)
    print(f"built {len(statute_index)} statute articles, {len(const_index)} constitution articles; {problems} problems")
    return 1 if problems else 0


def write_indexes(statute_index, const_index):
    lines = ["# Annotated Code of Maryland - article index", "",
             "Source: mgaleg.maryland.gov (see ../SOURCES.md for the retrieval date). One file per article. "
             "Every section is a `## Md. Code, <Article> § <n>` heading followed by its Source URL. "
             "`Titles` gives each title number and the line where it starts (`8:4410` = Title 8 starts at line 4410).", "",
             "| File | Article | Cite as | Short | MGA code | Sections | Titles (title:line) |", "|---|---|---|---|---|---|---|"]
    for code, label, fname, n, titles in statute_index:
        tl = ", ".join(f"{t}:{ln}" for t, ln in titles)
        lines.append(f"| `{fname}` | {label} | Md. Code Ann., {ABBREV.get(code, label)} § ... | {SHORT.get(code, '')} | `{code}` | {n} | {tl} |")
    (SKILL / "statute" / "INDEX.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    lines = ["# Maryland Constitution - article index", "",
             f"All articles are in `{CONST_FILE}`. Cite the Declaration of Rights as `Md. Const., Decl. of Rts. art. 24` "
             "and other articles as `Md. Const. art. IV, § 1`.", "",
             "| Article | MGA code | Starts at line | Sections |", "|---|---|---|---|"]
    for code, title, line, n in const_index:
        lines.append(f"| {title} | `{code}` | {line} | {n} |")
    (SKILL / "constitution" / "INDEX.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())

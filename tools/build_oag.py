#!/usr/bin/env python3
"""Convert Opinions of the Attorney General of Maryland (1993-present) to Markdown.

Input:  sources/oag/catalog.json and sources/oag/pdf/<year>/<name>.pdf (see fetch_oag.py)
Output: maryland-law/oag_opinions/<year>.md   one "## 79 Op. Att'y Gen. 347 (1994)" per opinion
        maryland-law/oag_opinions/INDEX.md    one line per opinion (citation | date | summary | file:line)

Opinions already present in the existing Markdown are reused when their PDF is not in the cache, so the
monthly refresh only downloads and extracts new opinions. Use --full to require every PDF.
Requires `pdftotext` (poppler-utils).
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import normalize_text  # noqa: E402
from oag_common import (FIRST_YEAR, OUT, ROOT, built_attachments, cite_text, citation_parts,  # noqa: E402
                        unpublished_heading, unpublished_number)

CACHE = ROOT / "sources" / "oag"
PDF_URL = "https://oag.maryland.gov/resources-info/Documents/pdfs/Opinions/{year}/{name}.pdf"

# running headers: "4      [110 Op. Att'y"  /  "Gen. 3]      5"
_HDR_EVEN = re.compile(r"^\s*(\d{1,4})\s+\[\s*\d{2,3}\s+Op\.?\s*Att", re.I)
_HDR_ODD = re.compile(r"^\s*Gen\.\s*\d+\s*\]\s+(\d{1,4})\s*$", re.I)
_DATE = re.compile(r"\b(January|February|March|April|May|June|July|August|September|October|November|December)"
                   r"\s+\d{1,2},\s+(19|20)\d\d\b")


_SHORT_OK = {"A", "AN", "OF", "TO", "IN", "ON", "BY", "OR", "AS", "AT", "BE", "IS", "IT", "NO", "V.", "§", "&",
             "US", "U.S.", "WE", "DO", "IF", "SO", "UP", "ME", "MD"}
_VOCAB = None


def vocab():
    """Word frequencies from the statute text, for re-segmenting letter-spaced OCR headings."""
    global _VOCAB
    if _VOCAB is None:
        import collections
        import math
        c = collections.Counter()
        for f in (ROOT / "maryland-law" / "statute").rglob("title-*.md"):
            c.update(re.findall(r"[a-z]+", f.read_text(encoding="utf-8").lower()))
        total = sum(c.values())
        _VOCAB = {w: math.log(total / n) for w, n in c.items() if n >= 3 or len(w) > 3}
    return _VOCAB


def is_garbled(line: str) -> bool:
    toks = [t for t in re.split(r"\s+", line) if t and re.search(r"[A-Z]", t)]
    short = [t for t in toks if len(t.strip(",.;:()")) <= 2 and t not in _SHORT_OK]
    return line.upper() == line and len(short) >= 3 and len(short) / max(len(toks), 1) > 0.3


def segment(letters: str) -> str:
    """Split a run of letters into the most probable words (Viterbi over word costs)."""
    v = vocab()
    w = letters.lower()
    n = len(w)
    best = [0.0] + [float("inf")] * n
    back = [0] * (n + 1)
    for i in range(1, n + 1):
        for j in range(max(0, i - 24), i):
            piece = w[j:i]
            cost = v.get(piece, 12.0 + 6.0 * len(piece))  # unknown pieces are expensive
            if best[j] + cost < best[i]:
                best[i], back[i] = best[j] + cost, j
    out, i = [], n
    while i > 0:
        out.append(letters[back[i]:i])
        i = back[i]
    return " ".join(reversed(out))


def fix_garbled(line: str) -> str:
    """Repair letter-spaced headings: 'CO NS TI TU TIO NA LL AW ) FR EE DO M' -> 'CONSTITUTIONAL LAW - FREEDOM'."""
    line = re.sub(r"\s\)\s", " — ", line)  # 1990s OCR read em dashes as ')'
    if not is_garbled(line):
        return line
    parts = re.split(r"(\s*[—–-]\s*|[,;:.]\s*)", line)
    fixed = []
    for part in parts:
        if re.fullmatch(r"[A-Z ]+", part or "") and part.strip():
            lead = " " if part.startswith(" ") else ""
            fixed.append(lead + segment(part.replace(" ", "")))
        else:
            fixed.append(part)
    return "".join(fixed)


def fix_small_caps(line: str) -> str:
    """'A UTHORITY T O I NITIATE' -> 'AUTHORITY TO INITIATE' (only on lines with several splits)."""
    rx = re.compile(r"\b([A-Z]) ([A-Z]{2,}|[A-Z]\b)")
    if len(rx.findall(line)) >= 2 and line.upper() == line:
        prev = None
        while prev != line:
            prev, line = line, rx.sub(r"\1\2", line, count=1)
    return line


def pdf_pages(pdf: Path) -> list[str]:
    out = subprocess.run(["pdftotext", "-layout", "-enc", "UTF-8", str(pdf), "-"],
                         capture_output=True, check=True).stdout.decode("utf-8", "replace")
    return out.split("\f")


def extract(pdf: Path, first_page: int) -> tuple[str, int | None]:
    """Return (markdown body with [*page] markers, detected first page)."""
    paras: list[str] = []
    cur: list[str] = []
    prev_indent = 0
    detected = None
    page_no = first_page

    def flush():
        if cur:
            text = " ".join(cur)
            text = re.sub(r"(\w)- (\w)", lambda m: m.group(1) + m.group(2) if m.group(2).islower() else m.group(0), text)
            paras.append(normalize_text(text))
            cur.clear()

    for pi, page in enumerate(pdf_pages(pdf)):
        lines = page.split("\n")
        nonblank = [i for i, l in enumerate(lines) if l.strip()]
        if not nonblank:
            continue
        # header with page number
        top = lines[nonblank[0]]
        m = _HDR_EVEN.match(top) or _HDR_ODD.match(top)
        if m:
            page_no = int(m.group(1))
            lines[nonblank[0]] = ""
        elif pi > 0:
            page_no += 1
        if pi == 0:
            detected = page_no if m else None
        # a bare page number at the bottom (first pages)
        last = nonblank[-1]
        if re.fullmatch(r"\s*\d{1,4}\s*", lines[last]) and int(lines[last]) in (page_no, page_no + 0):
            lines[last] = ""
        marker = f"[*{page_no}]"
        placed = False
        for raw in lines:
            if not raw.strip():
                flush()
                prev_indent = 0
                continue
            indent = len(raw) - len(raw.lstrip(" "))
            text = fix_garbled(fix_small_caps(raw.strip()))
            if re.fullmatch(r"\d{1,2}", text):  # footnote number on its own line
                flush()
                cur.append(f"[Footnote {text}]")
                prev_indent = 0
                continue
            continues_heading = text[:1] in "–-—" and cur and cur[-1].upper() == cur[-1]
            if cur and indent > prev_indent + 2 and not continues_heading:
                flush()
            if not placed:
                text = f"{marker} {text}"
                placed = True
            cur.append(text)
            prev_indent = indent
        flush()  # page break ends nothing logically, but keeps markers readable
    body = "\n\n".join(p for p in paras if p)
    # join paragraphs split only by a page break (no sentence end before the marker paragraph)
    body = re.sub(r"([a-z,;])\n\n(\[\*\d+\]) ([a-z])", r"\1 \2 \3", body)
    return body, detected


def ocr_pdf(pdf: Path) -> str | None:
    """OCR an image-only PDF with tesseract (cached in sources/oag/ocr/). None if tesseract is unavailable."""
    import shutil
    import tempfile
    cache = CACHE / "ocr" / pdf.parent.name / (pdf.stem + ".txt")
    if cache.exists():
        return cache.read_text(encoding="utf-8")
    if not (shutil.which("tesseract") and shutil.which("pdftoppm")):
        return None
    pages = []
    with tempfile.TemporaryDirectory() as d:
        subprocess.run(["pdftoppm", "-r", "300", "-gray", "-png", str(pdf), f"{d}/p"], check=True,
                       capture_output=True)
        for img in sorted(Path(d).glob("p-*.png")):
            out = subprocess.run(["tesseract", str(img), "-", "--psm", "4"], capture_output=True, check=True)
            pages.append(out.stdout.decode("utf-8", "replace"))
    paras = []
    for n, page in enumerate(pages, 1):
        paras.append(f"[Attachment page {n}]")
        for block in re.split(r"\n\s*\n", page):
            line = " ".join(l.strip() for l in block.splitlines() if l.strip())
            line = re.sub(r"(\w)- (\w)", lambda m: m.group(1) + m.group(2) if m.group(2).islower() else m.group(0), line)
            if line:
                paras.append(normalize_text(line))
    text = "\n\n".join(paras)
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(text, encoding="utf-8")
    return text


def headnote(body: str) -> str:
    """The all-caps topic lines before the date, e.g. 'PUBLIC ASSISTANCE — AUTHORITY TO ...'."""
    out = []
    for para in body.split("\n\n")[:8]:
        p = re.sub(r"^\[\*\d+\]\s*", "", para).strip()
        if _DATE.search(p) or p.startswith(("The Honorable", "Dear")):
            break
        if p and p.upper() == p and re.search(r"[A-Z]{3}", p):
            out.append(p)
    return re.sub(r"(?:\s*—\s*){2,}", " — ", " — ".join(out)).strip(" —")


def render(meta: dict, body: str) -> str:
    if not meta.get("summary"):
        meta["summary"] = headnote(body)
    date = _DATE.search(body[:3000])
    parts = [f"## {meta['cite']}", "", f"Source: <{meta['url']}>"]
    if meta.get("summary"):
        parts += ["", f"Summary: {normalize_text(meta['summary'])}"]
    if date:
        parts += ["", f"Date: {date.group(0)}"]
    return "\n".join(parts) + "\n\n" + body.rstrip() + "\n\n"


def existing_blocks() -> dict:
    """citation -> rendered block, from the current Markdown (for incremental builds)."""
    blocks = {}
    for f in OUT.glob("[0-9]*.md"):
        text = f.read_text(encoding="utf-8")
        for m in re.finditer(r"^## (.+)\n.*?(?=^## |\Z)", text, re.M | re.S):
            blocks[m.group(1)] = m.group(0).rstrip() + "\n\n"
    return blocks


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--full", action="store_true", help="re-extract every opinion from PDFs")
    a = ap.parse_args()
    items = json.loads((CACHE / "catalog.json").read_text(encoding="utf-8"))
    old = {} if a.full else existing_blocks()
    prev_manifest = built_attachments()
    by_year: dict[int, list] = {}
    seen = {}
    problems = []
    attachments = []  # image-only PDFs filed under an opinion (OCR'd below)
    for it in items:
        year = str(it.get("Year") or "")
        name = (it.get("Attachment") or "").strip()
        if not year.isdigit() or int(year) < FIRST_YEAR:
            continue
        by_title = citation_parts(it.get("Title") or "")
        by_file = citation_parts(name)
        parts = by_file or by_title  # file names are reliable; catalog titles are sometimes shifted
        unpub = None if parts else unpublished_number(it.get("Title") or "", name)
        if not name or not (parts or unpub):
            problems.append(f"no PDF/citation for catalog entry {it.get('Title')!r} ({year})")
            continue
        pdf = CACHE / "pdf" / year / f"{name}.pdf"
        summary = re.sub(r"\s*\bUnpublished\b\s*", " ", it.get("Summary") or "").strip() if unpub else (it.get("Summary") or "")
        meta = {"summary": summary.replace("\u200b", ""), "url": PDF_URL.format(year=year, name=name), "year": int(year)}
        if by_file and by_title and by_file != by_title:
            problems.append(f"{it.get('Title')}: file {name} disagrees with catalog title; using the file's "
                            "citation and the PDF's own headnote as summary")
            meta["summary"] = ""
        if unpub:
            meta["cite"] = unpublished_heading(unpub, year)
            if pdf.exists():
                body, _ = extract(pdf, 1)
                body = re.sub(r"\[\*\d+\] ?", "", body)  # unpublished opinions have no reporter pages
                block = render(meta, body)
            else:
                block = old.get(meta["cite"])
                if block is None:
                    problems.append(f"missing PDF and no existing text: {meta['cite']} ({pdf.name})")
                    continue
            if meta["cite"] in seen:
                problems.append(f"duplicate {meta['cite']}; keeping first")
                continue
            seen[meta["cite"]] = f"{year}/{name}"
            by_year.setdefault(int(year), []).append((10**6, int(unpub.split("-")[1]), meta, block))
            continue
        vol, page = parts
        if pdf.exists():
            body, detected = extract(pdf, page)
            if len(body.split()) < 50:
                attachments.append((year, name, pdf, parts, meta["url"]))
                continue
            if detected and detected != page:
                problems.append(f"{it.get('Title')}: catalog page {page} but PDF starts at page {detected}; "
                                "using PDF page and the PDF's own headnote as summary")
                page = detected
                meta["summary"] = ""
                body, _ = extract(pdf, page)
            meta["cite"] = cite_text(vol, page, year)
            block = render(meta, body)
        else:
            meta["cite"] = cite_text(vol, page, year)
            block = old.get(meta["cite"])
            if block is None:
                problems.append(f"missing PDF and no existing text: {meta['cite']} ({pdf.name})")
                continue
        if meta["cite"] in seen:
            problems.append(f"duplicate {meta['cite']} ({seen[meta['cite']]} and {name}); keeping first")
            continue
        seen[meta["cite"]] = f"{year}/{name}"
        by_year.setdefault(int(year), []).append((vol, page, meta, block))

    # Image-only attachments: OCR and append to the parent opinion (or skip if they only repeat
    # published pages of the opinion, which carry the reporter's running header).
    for year, name, pdf, parts, url in attachments:
        parent = cite_text(parts[0], parts[1], year)
        rows = by_year.get(int(year), [])
        hit = next((i for i, r in enumerate(rows) if r[2]["cite"] == parent), None)
        if hit is None:
            problems.append(f"{year}/{name}: image-only attachment with no parent opinion {parent}; skipped")
            continue
        text = ocr_pdf(pdf)
        if text is None:
            problems.append(f"{year}/{name}: image-only attachment; tesseract not available, skipped")
            continue
        if re.search(r"Gen\.\s*\d+\s*\]|\[\s*\d+\s+Op\.\s*Att", text[:400]):
            problems.append(f"{year}/{name}: scan of published pages already in {parent}; skipped")
            seen[f"att:{year}/{name}"] = f"{year}/{name}"
            continue
        date = _DATE.search(text[:2500])
        label = re.sub(r"^\d+oag\d+[_-]?", "", name, flags=re.I) or name
        att = (f"### Attachment to {parent}: {label}{' (' + date.group(0) + ')' if date else ''}\n\n"
               f"Source: <{url}>\n\n"
               "[Scanned attachment published with the opinion (correspondence or earlier advice). Text is OCR "
               "and may contain errors - check the PDF before quoting.]\n\n" + text.rstrip() + "\n\n")
        vol, page, meta, block = rows[hit]
        rows[hit] = (vol, page, meta, block + att)
        seen[f"att:{year}/{name}"] = f"{year}/{name}"
        problems.append(f"{year}/{name}: OCR'd attachment added to {parent}")

    OUT.mkdir(parents=True, exist_ok=True)
    for f in OUT.glob("[0-9]*.md"):
        f.unlink()
    index = ["# Opinions of the Attorney General of Maryland - index (1993-present)", "",
             "One line per opinion: `citation | date | official summary | file:line`. `[Editor's Note]` marks opinions "
             "with an editor's note, which often reports later changes in the law. Grep this file to find "
             "opinions on a topic, then read the opinion from that line. Source: "
             "<https://oag.maryland.gov/resources-info/Pages/search-opinions.aspx>. Opinions before 1993 "
             "(bound volumes 1-77) are not included.", ""]
    n = 0
    for year in sorted(by_year, reverse=True):
        rows = sorted(by_year[year], key=lambda r: (r[0], r[1]))
        head = (f"# Opinions of the Attorney General of Maryland - {year}\n\n"
                "Source: Office of the Attorney General, <https://oag.maryland.gov/resources-info/Pages/search-opinions.aspx>. "
                "Text extracted from the official PDFs; page breaks are marked [*page]. Unofficial copy for research only; "
                "not legal advice. Attorney General opinions interpret the law but are not binding on courts, and later "
                "statutes or decisions may supersede them.\n\n")
        out = [head]
        line = head.count("\n") + 1
        for vol, page, meta, block in rows:
            date = re.search(r"^Date: (.*)$", block, re.M)
            summ = re.search(r"^Summary: (.*)$", block, re.M)
            note = " [Editor's Note]" if re.search(r"Editor.s Note", block, re.I) else ""
            index.append(f"- {block.split(chr(10), 1)[0][3:]}{note} | {date.group(1) if date else ''} | "
                         f"{(summ.group(1) if summ else '')} | `{year}.md:{line}`")
            out.append(block)
            line += block.count("\n")
            n += 1
        (OUT / f"{year}.md").write_text("".join(out), encoding="utf-8")
    (OUT / "INDEX.md").write_text("\n".join(index) + "\n", encoding="utf-8")
    # Keep earlier entries (e.g. OCR'd attachments whose PDFs are not re-downloaded in CI) so the fetcher
    # never re-downloads something already built.
    manifest = set(seen.values()) | (prev_manifest if not a.full else set())
    (OUT / "manifest.json").write_text(json.dumps(sorted(manifest), indent=0) + "\n", encoding="utf-8")
    print(f"built {n} opinions in {len(by_year)} year files; {len(problems)} notes")
    for p in problems:
        print("  " + p, file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())

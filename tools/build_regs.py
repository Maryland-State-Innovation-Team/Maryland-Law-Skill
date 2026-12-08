#!/usr/bin/env python3
"""Convert the Code of Maryland Regulations (COMAR) from the Maryland Division
of State Documents' Open Law Library XML (github.com/maryland-dsd/law-xml-codified)
into Markdown under maryland-law/regs/.

regs/<NN>-<title-slug>.md   one file per COMAR title; "# COMAR NN.NN.NN" per chapter, "##" per regulation
regs/INDEX.md               one line per chapter with file:line (grep it to find the right chapter)

Usage: build_regs.py [path/to/law-xml-codified]   (default: sources/law-xml-codified)
"""
from __future__ import annotations

import datetime as dt
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import normalize_text, slugify  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "maryland-law"
NS = "{https://open.law/schemas/library}"
XI = "{http://www.w3.org/2001/XInclude}include"
URL = "https://regs.maryland.gov/us/md/exec/comar/{}"

BLOCK = {"para", "text", "include", "table", "aftertext", "section", "container", "annotations",
         "attachments", "reason", "p"}


def tag(el) -> str:
    t = el.tag
    return t.split("}", 1)[1] if isinstance(t, str) and "}" in t else (t if isinstance(t, str) else "")


def child(el, name):
    return el.find(NS + name)


def inline_text(el) -> str:
    """Flatten inline markup (cite, em, strong, sup, sub, a, br) to plain text."""
    parts = [el.text or ""]
    for c in el:
        t = tag(c)
        if t == "br":
            parts.append(" ")
        elif t == "sup":
            parts.append("^" + inline_text(c))
        elif t == "sub":
            parts.append("_" + inline_text(c))
        elif t == "img":
            parts.append("[image]")
        elif t == "table":
            parts.append(" [table] ")
        else:
            parts.append(inline_text(c))
        parts.append(c.tail or "")
    return "".join(parts)


def clean(s: str) -> str:
    return normalize_text(s.replace("\n", " "))


def render_table(tbl, indent: str) -> list[str]:
    rows = []
    for tr in tbl.iter(NS + "tr"):
        cells = [clean(inline_text(td)).replace("|", "\\|") for td in tr if tag(td) in ("td", "th")]
        rows.append(cells)
    if not rows:
        return []
    width = max(len(r) for r in rows)
    out = []
    for i, r in enumerate(rows):
        r = r + [""] * (width - len(r))
        out.append(indent + "| " + " | ".join(r) + " |")
        if i == 0:
            out.append(indent + "|" + "---|" * width)
    return [""] + out + [""]


def render_text_el(el, indent: str) -> list[str]:
    """A <text> may hold inline content or a table."""
    tables = [c for c in el if tag(c) == "table"]
    out = []
    if tables:
        lead = clean(el.text or "")
        if lead:
            out.append(indent + lead)
        for t in tables:
            out += render_table(t, indent)
            tail = clean(t.tail or "")
            if tail:
                out.append(indent + tail)
        return out
    s = clean(inline_text(el))
    return [indent + s] if s else []


def render_annotations(el, indent: str) -> list[str]:
    out = []
    for a in el.iter(NS + "annotation"):
        if a.get("display") == "false":
            continue
        s = clean(inline_text(a))
        if not s:
            continue
        typ = a.get("type", "Note")
        if typ == "History":
            typ = "History"
        out.append(f"{indent}{typ}: {s}")
    return out


def render_body(el, level: int) -> list[str]:
    """Render children of a section/para/include. level = nesting depth for indentation."""
    indent = "  " * level
    out: list[str] = []
    for c in el:
        t = tag(c)
        if t in ("num", "heading", "prefix", "annotations"):
            continue
        if t == "text":
            out += render_text_el(c, indent)
        elif t == "aftertext":
            s = clean(inline_text(c))
            if s:
                out.append(indent + s)
        elif t == "para":
            out += render_para(c, level)
        elif t == "include":
            out += render_body(c, level + 1)
        elif t == "table":
            out += render_table(c, indent)
        elif t == "reason":
            out.append(indent + "[" + clean(inline_text(c)) + "]")
        elif t == "p":
            out.append(indent + clean(inline_text(c)))
        elif t in ("section", "container"):
            out += render_nested(c, level)
        elif t == "attachments":
            out += render_attachments(c, indent)
    return out


def render_para(p, level: int) -> list[str]:
    indent = "  " * level
    num = clean(inline_text(child(p, "num"))) if child(p, "num") is not None else ""
    head = clean(inline_text(child(p, "heading"))) if child(p, "heading") is not None else ""
    body = render_body(p, level + 1)
    first = " ".join(x for x in (num, head) if x)
    # Merge "A." with its first text line: "A. Scope. These regulations..."
    if body and first and not body[0].startswith("  " * (level + 1) + "|") and body[0].strip():
        lead = body[0].strip()
        return [indent + first + " " + lead] + body[1:]
    return ([indent + first] if first else []) + body


def render_nested(el, level: int) -> list[str]:
    indent = "  " * level
    bits = [clean(inline_text(child(el, n))) for n in ("prefix", "num", "heading") if child(el, n) is not None]
    out = [indent + " ".join(b for b in bits if b)] if any(bits) else []
    out += render_body(el, level + 1)
    ann = child(el, "annotations")
    if ann is not None:
        out += render_annotations(ann, indent)
    return out


def render_attachments(el, indent: str) -> list[str]:
    out = []
    for a in el.iter(NS + "attachment"):
        url = a.get("url", "")
        if url.startswith("/"):
            url = "https://regs.maryland.gov" + url
        out.append(f"{indent}Attachment ({a.get('name', '')}): <{url}>")
    return out


def load(path: Path) -> ET.Element:
    return ET.parse(path).getroot()


def num_of(el) -> str:
    n = child(el, "num")
    return clean(inline_text(n)) if n is not None else ""


def heading_of(el) -> str:
    h = child(el, "heading")
    return clean(inline_text(h)) if h is not None else ""


def short_slug(s: str, n: int = 60) -> str:
    s = slugify(s)
    if len(s) > n:
        s = s[:n].rsplit("-", 1)[0]
    return s or "untitled"


def render_chapter(root: ET.Element, cite: str, title_label: str, subtitle_label: str, retrieved: str) -> str:
    heading = heading_of(root) or (f"Executive Orders {num_of(root)}" if "EXECUTIVE ORDERS" in subtitle_label else f"Chapter {num_of(root)}")
    lines = [f"# COMAR {cite} - {heading}", "",
             f"{title_label} > {subtitle_label} > Chapter {num_of(root)}", "",
             f"Source: Maryland Division of State Documents, <{URL.format(cite)}> "
             "(data: github.com/maryland-dsd/law-xml-codified). "
             "Unofficial copy for research only; not legal advice.", ""]
    pre = []
    for c in root:
        t = tag(c)
        if t in ("text", "p", "reason", "aftertext"):
            if t == "text":
                pre += render_text_el(c, "")
            elif t == "reason":
                pre.append("[" + clean(inline_text(c)) + "]")
            else:
                pre.append(clean(inline_text(c)))
    ann = child(root, "annotations")
    if ann is not None:
        pre += render_annotations(ann, "")
    if pre:
        lines += para_spacing([l for l in pre if l])
    for sec in root:
        t = tag(sec)
        if t == "section":
            lines += render_regulation(sec, cite)
        elif t == "container":
            lines += [f"### {' '.join(b for b in (clean(inline_text(child(sec, 'prefix'))) if child(sec, 'prefix') is not None else '', num_of(sec), heading_of(sec)) if b)}", ""]
            for s2 in sec:
                if tag(s2) == "section":
                    lines += render_regulation(s2, cite)
                elif tag(s2) in ("text", "para"):
                    lines += para_spacing(render_text_el(s2, "") if tag(s2) == "text" else render_para(s2, 0))
        elif t == "attachments":
            lines += [""] + render_attachments(sec, "")
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).rstrip() + "\n"


def render_regulation(sec, chapter_cite: str) -> list[str]:
    num = num_of(sec)
    reg = chapter_cite + num if num.startswith(".") else f"{chapter_cite}.{num}"
    head = heading_of(sec)
    prefix = clean(inline_text(child(sec, "prefix"))) if child(sec, "prefix") is not None else "Regulation"
    label = f"COMAR {reg}" + (f" - {head}" if head else "")
    if prefix not in ("Regulation", ""):
        label += f" ({prefix})"
    out = [f"## {label}", "", f"Source: <{URL.format(reg)}>"]
    if sec.get("emergency") == "true":
        out += ["", "Status: EMERGENCY REGULATION (temporary; see Emergency Action note below)"]
    out.append("")
    body = render_body(sec, 0)
    ann = child(sec, "annotations")
    if ann is not None:
        body += [""] + render_annotations(ann, "")
    out += para_spacing(body)
    out.append("")
    return out


def para_spacing(body: list[str]) -> list[str]:
    """Blank line between paragraphs, but keep Markdown table rows contiguous."""
    out = []
    for i, b in enumerate(body):
        nxt = body[i + 1] if i + 1 < len(body) else ""
        is_row = b.lstrip().startswith("|")
        out.append(b if (is_row and nxt.lstrip().startswith("|")) or not b else b + "\n")
    return out


def includes(el, base: Path) -> list[Path]:
    return [(base.parent / x.get("href")).resolve() for x in el.iter(XI)]


def main() -> int:
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "sources" / "law-xml-codified"
    comar = src / "us" / "md" / "exec" / "comar"
    try:
        commit = subprocess.run(["git", "-C", str(src), "log", "-1", "--format=%H %cs"], capture_output=True,
                                text=True, check=True).stdout.strip()
    except Exception:
        commit = "unknown"
    retrieved = dt.date.today().isoformat()
    out_root = SKILL / "regs"
    shutil.rmtree(out_root, ignore_errors=True)
    out_root.mkdir(parents=True)

    index = ["# COMAR (Code of Maryland Regulations) - chapter index", "",
             "Built from github.com/maryland-dsd/law-xml-codified (see ../SOURCES.md for the commit and date). "
             "Human-readable official site: https://regs.maryland.gov/. One line per chapter: "
             "`citation | title > subtitle > chapter heading | file:line where the chapter starts`. Grep this file "
             "(case-insensitive) to find the right chapter, then read the file from that line.", ""]
    n_ch = n_reg = n_empty = 0
    top = comar / "index.xml"
    for tpath in includes(load(top), top):
        troot = load(tpath)
        tnum, thead = num_of(troot), heading_of(troot)
        fname = f"{tnum}-{short_slug(thead, 50)}.md"
        head = (f"# COMAR Title {tnum} - {thead}\n\n"
                f"Source: Maryland Division of State Documents, <{URL.format(tnum)}> "
                "(data: github.com/maryland-dsd/law-xml-codified). Unofficial copy for research only; "
                "not legal advice. Each chapter starts with a `# COMAR NN.NN.NN - Heading` line; "
                "each regulation is a `## COMAR NN.NN.NN.NN` heading.\n\n")
        parts = [head]
        line = head.count("\n") + 1
        index += [f"## Title {tnum} - {thead} (`{fname}`)", ""]
        for spath in includes(troot, tpath):
            sroot = load(spath)
            snum, shead = num_of(sroot), heading_of(sroot)
            for cpath in includes(sroot, spath):
                croot = load(cpath)
                cnum, chead = num_of(croot), heading_of(croot) or (f"Executive Orders {num_of(croot)}" if shead == "EXECUTIVE ORDERS" else "")
                cite = f"{tnum}.{snum}.{cnum}"
                md = render_chapter(croot, cite, f"Title {tnum} {thead}", f"Subtitle {snum} {shead}", retrieved)
                n_here = md.count("\n## COMAR ")
                if n_here == 0:
                    # vacant/repealed placeholder: list it in the index only
                    reason = child(croot, "reason")
                    status = clean(inline_text(reason)) if reason is not None else "no regulations"
                    index.append(f"- {cite} | {thead} > {shead} > {chead or 'Chapter ' + cnum} | ({status}; not included)")
                    n_empty += 1
                    continue
                md += "\n"
                index.append(f"- {cite} | {thead} > {shead} > {chead} | `{fname}:{line}`")
                parts.append(md)
                line += md.count("\n")
                n_ch += 1
                n_reg += n_here
        index.append("")
        (out_root / fname).write_text("".join(parts), encoding="utf-8")
    (out_root / "INDEX.md").write_text("\n".join(index), encoding="utf-8")
    (ROOT / "sources" / "regs_commit.txt").write_text(commit, encoding="utf-8")
    print(f"built {n_ch} COMAR chapters, {n_reg} regulations ({n_empty} empty/repealed chapters indexed only)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Validate the skill folder and zip it into dist/maryland-law.skill.

A .skill file is a zip whose single top-level folder is the skill directory
(maryland-law/SKILL.md, maryland-law/scripts/..., ...).

  python tools/package_skill.py [--version 2026.12.08] [--out dist/maryland-law.skill]
"""
from __future__ import annotations

import argparse
import datetime as dt
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "maryland-law"
EXCLUDE_DIRS = {"__pycache__", ".pytest_cache"}
MAX_BYTES = 30 * 1000 * 1000  # claude.ai: "Maximum size is 30 MB" (treat MB conservatively as 10^6)
MAX_FILES = 200               # Gemini rejects "too many files"; exact limit unknown


def parse_frontmatter(text: str) -> dict:
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not m:
        raise ValueError("SKILL.md must start with YAML frontmatter")
    fm, key = {}, None
    for line in m.group(1).splitlines():
        if re.match(r"^\S[^:]*:", line):
            key, _, val = line.partition(":")
            fm[key.strip()] = val.strip().strip('"')
        elif key and line.startswith(" "):
            fm[key] = (fm[key] + "\n" + line) if fm[key] else line
    return fm


def validate(skill_dir: Path) -> list[str]:
    """Check the agentskills.io spec constraints. Returns a list of problems."""
    errs = []
    p = skill_dir / "SKILL.md"
    if not p.exists():
        return ["SKILL.md missing"]
    text = p.read_text(encoding="utf-8")
    try:
        fm = parse_frontmatter(text)
    except ValueError as e:
        return [str(e)]
    name = fm.get("name", "")
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", name) or len(name) > 64:
        errs.append(f"invalid name {name!r}")
    if name != skill_dir.name:
        errs.append(f"name {name!r} must match directory {skill_dir.name!r}")
    desc = fm.get("description", "")
    if not desc or len(desc) > 1024:
        errs.append(f"description must be 1-1024 chars (got {len(desc)})")
    if "compatibility" in fm and len(fm["compatibility"]) > 500:
        errs.append("compatibility > 500 chars")
    body_lines = text.split("\n---\n", 1)[1].count("\n") if "\n---\n" in text else 0
    if body_lines > 500:
        errs.append(f"SKILL.md body is {body_lines} lines (spec recommends < 500)")
    return errs


def set_version(version: str):
    p = SKILL / "SKILL.md"
    text = p.read_text(encoding="utf-8")
    new = re.sub(r'(\n  data-version: )"?[^"\n]*"?', rf'\g<1>"{version}"', text, count=1)
    p.write_text(new, encoding="utf-8")


def package(out: Path) -> tuple[int, int]:
    out.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for f in sorted(SKILL.rglob("*")):
            if f.is_dir() or EXCLUDE_DIRS & set(f.parts) or f.suffix in (".pyc",):
                continue
            z.write(f, f.relative_to(SKILL.parent).as_posix())
            n += 1
    return n, out.stat().st_size


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", help="data version to stamp into SKILL.md metadata (default: today)")
    ap.add_argument("--out", default=str(ROOT / "dist" / "maryland-law.skill"))
    a = ap.parse_args()
    set_version(a.version or dt.date.today().strftime("%Y.%m.%d"))
    errs = validate(SKILL)
    if errs:
        print("validation failed:\n  " + "\n  ".join(errs), file=sys.stderr)
        return 1
    n, size = package(Path(a.out))
    print(f"wrote {a.out}: {n} files, {size / 1e6:.1f} MB")
    if size > MAX_BYTES:
        print(f"ERROR: {size / 1e6:.1f} MB exceeds the {MAX_BYTES / 1e6:.0f} MB upload limit of claude.ai; "
              "consider splitting statutes and COMAR into two skills.", file=sys.stderr)
        return 2
    if n > MAX_FILES:
        print(f"ERROR: {n} files exceeds the {MAX_FILES}-file budget.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())

---
name: maryland-law
description: Full text of Maryland law for research - the Maryland Constitution and Declaration of Rights, all 36 articles of the Annotated Code of Maryland (statutes), and the Code of Maryland Regulations (COMAR, including Governor's Executive Orders) - with a search/citation tool and guidance for finding, quoting, and citing provisions with links to the official sources. Use when a user asks what Maryland law, a Maryland statute, regulation, COMAR chapter, or the Maryland Constitution says; asks about Maryland requirements, rights, deadlines, penalties, licenses, fees, taxes, or agency rules; or cites something like "CR § 3-202", "Real Property 8-203", or "COMAR 10.09.24". Research use only - not legal advice and not an official source.
license: MIT (code). Statute and constitution text from mgaleg.maryland.gov; COMAR text CC BY-NC-SA 4.0 State of Maryland. See SOURCES.md.
compatibility: Designed for CLI agents (Claude Code, Codex CLI, Gemini CLI) with shell, grep, and file access; ~4,300 files / ~134 MB, too large for web-UI skill uploads. scripts/mdlaw.py needs Python 3.8+ (standard library only). No network required.
metadata:
  author: Maryland State Innovation Team
  data-version: "2026.12.08"
---

# Maryland Law (Constitution, Statutes, COMAR)

> **Disclaimer - always pass this on.** This is an unofficial copy of Maryland law, provided for research only.
> It is **not legal advice** and **not an official source** of Maryland law. It contains only the text of
> the law: it does **not** account for case law, court decisions, Attorney General opinions, or any judicial
> or agency interpretation, and it may be out of date (see `SOURCES.md` for the data version). Text can
> change after each legislative session or Maryland Register issue. Before relying on anything, verify the
> text at the official **Source** URL given with each section, and consult a licensed Maryland attorney
> or the responsible agency for advice about a specific situation.

## What is here

| Folder | Contents | One file per | Section heading format |
|---|---|---|---|
| `constitution/` | Constitution of Maryland + Declaration of Rights | article | `## Md. Const., Art. IV, § 1` / `## Md. Const., Declaration of Rights, Art. 24` |
| `statute/<article>/` | Annotated Code of Maryland, 36 articles | title (`title-08.md` = §§ 8-xxx) | `## Md. Code, Real Property § 8-203` |
| `regs/<title>/<subtitle>/` | COMAR, 35+ titles | chapter (`10.09.24-...md`) | `## COMAR 10.09.24.02 - Definitions.` |

Every section is followed by a `Source: <url>` line linking to the official page
(mgaleg.maryland.gov for statutes/constitution, regs.maryland.gov for COMAR). Indexes:
`statute/INDEX.md` (article names, abbreviations, titles), `constitution/INDEX.md`,
`regs/INDEX.md` (every COMAR chapter with its title > subtitle > chapter heading - very useful to grep).
`SOURCES.md` has the data version and known gaps.

Text is normalized for searching: straight quotes (`"`, `'`), ASCII hyphens in section numbers
(`8-203`, never `8–203`). Nesting is shown by 2-space indentation: `(a)` > `(1)` > `(i)` > `1.` > `A.`.

## How to research a question

1. **Translate the question into the law's vocabulary** before searching. Statutes say "landlord/tenant",
   "motor vehicle", "minor", "individual", "unit", "licensee"; agencies' regulations say "the
   Administration", "the Board". See `references/search-guide.md` for a topic-to-article map and synonyms.
2. **Pick the right body of law.** Rights, crimes, taxes, deadlines and penalties set by the General
   Assembly are in `statute/`; the details an agency adopts to implement a statute (forms, fees,
   procedures, standards) are in `regs/`; fundamental rights and structure of government are in
   `constitution/`. Usually find the statute first, then the regulations that implement it.
3. **Search.** Either:
   - `python scripts/mdlaw.py search "security deposit" --scope statute` - ranked section-level results
     with file:line and Source URL (`--in real-property` narrows to one article or folder; `--all` requires
     every term); or
   - `grep -rn -i "security deposit" statute/real-property/` - exact, fast, and works without Python.
   - Find the right COMAR chapter fast: `grep -i "child care" regs/INDEX.md`.
4. **Read the whole section, then its neighbors.** Open the file at the reported line. Check the
   definitions section for the subtitle (usually the first section, e.g. `§ 8-101`, `.02 Definitions`),
   exceptions, and cross-referenced sections (`python scripts/mdlaw.py get "RP 8-203"`).
5. **Answer with citations and links.** Quote the operative language, cite each provision, and give its
   Source URL. Note status lines (e.g. `IN EFFECT`, `// EFFECTIVE UNTIL ... //`, `EMERGENCY REGULATION`,
   `[Repealed]`) when relevant. End with the disclaimer.

## Looking up a citation

`python scripts/mdlaw.py get "<citation>"` accepts most common forms:
`CR 3-202`, `Crim. Law § 3-202`, `Criminal Law Article, §3-202`, `Md. Code Ann., Real Prop. § 8-203`,
`HG 4-301`, `COMAR 10.09.24.02`, `10.09.24` (whole chapter), `Md. Const. art. IV, § 1`,
`Declaration of Rights art. 24`. Without Python: `grep -n "^## .*Real Property § 8-203$" statute/real-property/title-08.md`.

`python scripts/mdlaw.py toc RP 8` prints the first line of every section in a title (statutes have
no official catchlines in this data, so this is the quickest outline). `toc 26.11` lists COMAR chapters;
`toc 10.15.03` lists the regulations in one chapter with line numbers.

## Citing

- Statutes: `Md. Code Ann., Real Prop. § 8-203` (Maryland courts also write `RP § 8-203`). Abbreviations
  are in `statute/INDEX.md`.
- Regulations: `COMAR 10.09.24.02B(1)` (title.subtitle.chapter.regulation then subsection letters/numbers).
- Constitution: `Md. Const. art. IV, § 1`; `Md. Const., Decl. of Rts. art. 24`.
- Always include the Source URL from the section, e.g.
  `https://mgaleg.maryland.gov/mgawebsite/Laws/StatuteText?article=grp&section=8-203&enactments=false`
  or `https://regs.maryland.gov/us/md/exec/comar/10.09.24.02`.

## Limits to tell users about

- Text only - no case law or interpretation; courts may read the words differently than they appear.
- Not official and possibly stale; check `SOURCES.md` for the data version and the Source URL for current text.
- No county/municipal codes, Baltimore City Charter, session laws (Chapters), bills, or federal law.
- Statute sections have no catchlines here; COMAR attachments/forms and images are linked, not included.

More: `references/search-guide.md` (search strategy, topic map, synonyms, pitfalls).

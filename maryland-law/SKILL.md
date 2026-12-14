---
name: maryland-law
description: Full text of Maryland law for research - the Maryland Constitution and Declaration of Rights, all 36 articles of the Annotated Code of Maryland (statutes), the Code of Maryland Regulations (COMAR, including Governor's Executive Orders), and Opinions of the Maryland Attorney General (1993-present) - with a search/citation tool and guidance for finding, quoting, and citing provisions with links to the official sources. Use when a user asks what Maryland law, a Maryland statute, regulation, COMAR chapter, or the Maryland Constitution says; asks about Maryland requirements, rights, deadlines, penalties, licenses, fees, taxes, or agency rules; asks how the Attorney General has interpreted a law; or cites something like "CR § 3-202", "Real Property 8-203", "COMAR 10.09.24", or "110 Op. Att'y Gen. 3". Research use only - not legal advice and not an official source.
license: MIT (code). Statute and constitution text from mgaleg.maryland.gov; COMAR text CC BY-NC-SA 4.0 State of Maryland; AG opinions from oag.maryland.gov. See SOURCES.md.
compatibility: Designed for CLI agents (Claude Code, Codex CLI, Gemini CLI) with shell, grep, and file access; ~4,300 files / ~134 MB, too large for web-UI skill uploads. scripts/mdlaw.py needs Python 3.8+ (standard library only). No network required.
metadata:
  author: Maryland State Innovation Team
  data-version: "2026.12.11"
---

# Maryland Law (Constitution, Statutes, COMAR, AG Opinions)

> **Disclaimer - always pass this on.** For research purposes only. This is **not an official source** of Maryland law and **not legal advice**, and using it does not create an attorney-client relationship.
>
> It contains the text of the Maryland Constitution, statutes, and regulations (COMAR), plus published
> Opinions of the Attorney General from 1993 onward. AG opinions are the Attorney General's legal advice: they are
> persuasive but **not binding** on courts, and later legislation or court decisions may supersede them.
>
> It does **not** include case law, and courts may interpret the law differently than its text or the Attorney
> General suggests. If case law is added from CourtListener, treat those cases as a starting point, not a complete
> or verified review, and check that they are still good law.
>
> The text may be incomplete or out of date (see `SOURCES.md` for the data version) and may contain conversion or
> OCR errors. Verify against the official source linked from each section, and consult a licensed Maryland
> attorney or the responsible agency for advice about a specific situation.

## What is here

| Folder | Contents | One file per | Section heading format |
|---|---|---|---|
| `constitution/` | Constitution of Maryland + Declaration of Rights | article | `## Md. Const., Art. IV, § 1` / `## Md. Const., Declaration of Rights, Art. 24` |
| `statute/<article>/` | Annotated Code of Maryland, 36 articles | title (`title-08.md` = §§ 8-xxx) | `## Md. Code, Real Property § 8-203` |
| `regs/<title>/<subtitle>/` | COMAR, 35+ titles | chapter (`10.09.24-...md`) | `## COMAR 10.09.24.02 - Definitions.` |
| `oag_opinions/` | Opinions of the Attorney General, 1993-present | year (`2025.md`) | `## 110 Op. Att'y Gen. 3 (2025)` / `## Md. Att'y Gen. Op. No. 96-011 (1996) (unpublished)` |

Every section is followed by a `Source: <url>` line linking to the official page
(mgaleg.maryland.gov for statutes/constitution, regs.maryland.gov for COMAR, the opinion PDF on
oag.maryland.gov for opinions). Opinions also have `Summary:` and `Date:` lines, and `[*349]` page markers.
Indexes: `oag_opinions/INDEX.md` (every opinion's citation, date, official summary, file:line),
`statute/INDEX.md` (article names, abbreviations, titles), `constitution/INDEX.md`,
`regs/INDEX.md` (every COMAR chapter with its title > subtitle > chapter heading - very useful to grep).
`SOURCES.md` has the data version and known gaps.

Text is normalized for searching: straight quotes (`"`, `'`), ASCII hyphens in section numbers
(`8-203`, never `8–203`). Nesting is shown by 2-space indentation: `(a)` > `(1)` > `(i)` > `1.` > `A.`.

## How to research a question

Run commands from this skill folder. Use `python3` (use `python` only if `python3` is missing).
`M="python3 scripts/mdlaw.py"` saves typing.

1. **Orient first.** For any topic you don't already know the Code article for, read the topic map
   and synonym list in `references/search-guide.md` (1 read; it usually saves several searches).
2. **Translate the question into the law's vocabulary.** "sick leave" -> `earned sick and safe leave`,
   "cell phone" -> `handheld telephone`, "drunk driving" -> `under the influence of alcohol per se`,
   "sue" -> `civil action`. Agency rules say "the Administration", "the Board", "licensee".
3. **Pick the body of law.** Rights, crimes, taxes, deadlines, and penalties set by the General Assembly
   are in `statute/`. Agency details (forms, fees, procedures, standards, ratios, temperatures) are in
   `regs/`. Fundamental rights and government structure are in `constitution/`. Usually find the
   statute first, then the regulations that implement it (COMAR chapters name it on their `Authority:` line).
4. **Search** - pick one:
   - `$M search "security deposit 45 days" --scope statute [--in real-property]` - ranked sections with
     `file:start-end`, the best-matching subsection as a pinpoint cite, and the Source URL.
   - `grep -rn -i "security deposit" statute/real-property/` - exact; then `$M where FILE:LINE` turns any
     grep hit into a pinpoint citation (e.g. `Md. Code, Real Property § 8-203(e)(4)`) and Source URL.
   - COMAR chapters: `grep -i "child care" regs/INDEX.md`, then `$M toc 13A.16.08`.
   - Defined terms: `$M defs "personal use amount" [--in criminal-law]` (operative numbers often live in
     definitions; list-style definitions print with their items).
   - Long sections: `$M toc "TP 14-833"` outlines the subsections so you can `get` just the one you need.
5. **Read with `get`, not `sed`/`cut`.** `$M get "RP 8-203"` prints the whole section (never truncated),
   `$M get "RP 8-203(e)"` just a subsection. Lines can be 1,000+ characters - don't pipe through
   `cut`; use `fold -w 200` if you must. Then check the definitions section for the subtitle (usually
   the first section, e.g. `§ 8-101`, `.02 Definitions`), exceptions ("Except as provided in..."),
   applicability ("This section does not apply..."), and cross-referenced sections.
6. **Answer with citations and links.** Quote the operative language, pinpoint-cite each provision,
   and give its Source URL. Mention status notes (`IN EFFECT`, `// EFFECTIVE UNTIL ... //`,
   `EMERGENCY REGULATION`, `[Repealed]`) when relevant. End with the disclaimer, including the data
   version shown at the bottom of `mdlaw.py` output (also in `SOURCES.md`).

## Looking up a citation

`$M get "<citation>"` accepts most common forms, with optional pinpoints:
`CR 3-202`, `Crim. Law § 3-202(a)(1)`, `Criminal Law Article, §3-202`, `Md. Code Ann., Real Prop. § 8-203`,
`HG 4-301`, `Envir. 4-203`, `COMAR 10.09.24.02B(8)`, `10.09.24` (whole chapter), `Md. Const. art. IV, § 1`,
`Declaration of Rights art. 24`. Without Python: `grep -n "^## .*Real Property § 8-203$" statute/real-property/title-08.md`
and read to the next `## ` line.

`$M toc RP 8` prints the first line of every section in a title (statutes have no official catchlines
in this data, so this is the quickest outline). `toc 26.11` lists COMAR chapters; `toc 10.15.03` lists
the regulations in one chapter with line numbers.

## Case law (optional: CourtListener MCP)

This skill has no court decisions. If a **CourtListener** MCP server is connected (Free Law Project's free,
non-profit case-law service), use it after finding the provision here to add Maryland appellate decisions
interpreting it, and to verify any case citations. Free accounts are limited to **5 requests/minute, 50/hour,
125/day** ([limits and membership](https://free.law/membership/)) - plan a few calls per question. Read
`references/case-law.md` first: setup, rate limits, Maryland court IDs, query patterns, and caveats.
If it is configured but its tools are missing or fail with authentication errors, the sign-in has
expired: ask the user to re-authenticate (Claude Code: `/mcp` > courtlistener > re-authenticate) and wait,
rather than answering without case law. If it is not connected at all, say that the answer does not account
for case law and suggest CourtListener (<https://www.courtlistener.com/>) or a Maryland attorney.

## Attorney General opinions

Use them to see how the Attorney General has **interpreted** a statute, regulation, or constitutional
provision - usually after you have found the provision itself.

- Find opinions on a provision: `$M cites "PS 3-104"` (handles "PS § 3-104", "Public Safety Article,
  § 3-104", ...); on a topic: `grep -i "open meetings" oag_opinions/INDEX.md` or
  `$M search "..." --scope oag_opinions`. INDEX.md has only each opinion's official summary, which
  may not name the issue you care about - also grep the opinion text itself
  (`grep -rn -i "<key term>" oag_opinions/*.md`) and use `where` on hits.
- Read: `$M get "110 Op. Att'y Gen. 3" --conclusion` (summary + Conclusion section) first, then the whole
  opinion or one page (`$M get "110 Op. Att'y Gen. 3, 7"`); a grep hit's page: `$M where oag_opinions/2025.md:LINE`.
- `[Editor's Note]` in `oag_opinions/INDEX.md` marks opinions with a note, usually about later legislation.
- A few opinions (2008) include `### Attachment to ...` blocks: scanned correspondence or earlier AG advice
  letters published with the opinion, as OCR text. Cite them as attachments and check the PDF before quoting.
- Opinions cite sections inconsistently (`CP §10-201`, `CP § 10-201`): grep with `§ \?` or use `$M cites`.
- Always say an opinion is **advisory, not binding**, give its date, and check current law: read the
  current text of the sections it cites, **and** grep the current article for the opinion's key terms -
  later-enacted sections can change the result without amending the cited ones. Older opinions cite
  provisions since recodified, which `cites` cannot bridge - e.g. the Public Information Act moved from
  State Government §§ 10-611 to 10-630 to General Provisions Title 4 (2014), and "Article 27" became the
  Criminal Law and Criminal Procedure Articles (2001-2002). Search by subject as well as by `cites`.
  If a cited section's current text is unrelated to the opinion, the provision moved: grep the current
  Code for language the opinion quotes (see "Provisions move" in `references/search-guide.md`).
- Opinions before 1993 (bound volumes 1-77) are not included.

## Citing

- Statutes: `Md. Code Ann., Real Prop. § 8-203` (Maryland courts also write `RP § 8-203`). Abbreviations
  are in `statute/INDEX.md`.
- Regulations: `COMAR 10.09.24.02B(1)` (title.subtitle.chapter.regulation then subsection letters/numbers).
- Constitution: `Md. Const. art. IV, § 1`; `Md. Const., Decl. of Rts. art. 24`.
- AG opinions: `110 Op. Att'y Gen. 3, 7 (2025)` (volume, first page, pinpoint page, year); unpublished:
  `Md. Att'y Gen. Op. No. 96-011 (1996) (unpublished)`.
- Always include the Source URL from the section, e.g.
  `https://mgaleg.maryland.gov/mgawebsite/Laws/StatuteText?article=grp&section=8-203&enactments=false`
  or `https://regs.maryland.gov/us/md/exec/comar/10.09.24.02`.

## Limits to tell users about

- No case law in the skill; courts may read the words differently than they appear. AG opinions are
  advisory only. Case law found through CourtListener is not a citator check (see `references/case-law.md`).
- Not official and possibly stale; check `SOURCES.md` for the data version and the Source URL for current text.
- No county/municipal codes, Baltimore City Charter, session laws (Chapters), bills, or federal law.
- Statute sections have no catchlines here; COMAR attachments/forms and images are linked, not included.
- No agency guidance, manuals, forms, or policies (e.g. how many job contacts UI requires each week):
  if the text doesn't say, stop searching and refer the user to the agency.
- COMAR is the codified text as of the date in `SOURCES.md`. Register amendments effective after that
  date are listed by chapter in `regs/PENDING.md`; `mdlaw.py` prints a WARNING for affected chapters. If
  you read COMAR with grep instead, check `grep "^10.15.03 " regs/PENDING.md` and tell the user.
- COMAR can lag behind statutes - when a regulation conflicts with a newer statute, the statute controls;
  say so and compare the regulation's `History:` dates.

More: `references/search-guide.md` (topic map, synonyms, search tactics, reading pitfalls, answer template);
`references/case-law.md` (using the CourtListener MCP for Maryland case law).

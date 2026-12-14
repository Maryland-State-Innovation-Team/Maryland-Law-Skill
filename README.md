# Maryland Law Skill

An [Agent Skills](https://agentskills.io/)-compliant skill that gives AI agents the full text of
Maryland law, plus guidance and a small search/citation tool for finding, quoting, and citing it:

| Folder | Contents | Official source |
|---|---|---|
| [`maryland-law/constitution/`](maryland-law/constitution) | Constitution of Maryland and Declaration of Rights | [Maryland General Assembly](https://mgaleg.maryland.gov/mgawebsite/Laws/Statutes) |
| [`maryland-law/statute/`](maryland-law/statute) | Annotated Code of Maryland (all 36 articles, ~40,000 sections) | [Maryland General Assembly](https://mgaleg.maryland.gov/mgawebsite/Laws/Statutes) |
| [`maryland-law/regs/`](maryland-law/regs) | Code of Maryland Regulations (COMAR), including Executive Orders | [Division of State Documents](https://regs.maryland.gov/) via [maryland-dsd/law-xml-codified](https://github.com/maryland-dsd/law-xml-codified/tree/current-cc-by-nc-sa) (branch `current-cc-by-nc-sa`) |
| [`maryland-law/oag_opinions/`](maryland-law/oag_opinions) | Opinions of the Attorney General of Maryland, 1993-present (one file per year; advisory, not binding) | [Office of the Attorney General](https://oag.maryland.gov/resources-info/Pages/search-opinions.aspx) (text extracted from the official PDFs) |

Every section in the data is a Markdown `##` heading with its citation, followed by a `Source:` link
to the official page for that section.

> [!IMPORTANT]
> **Disclaimer.** For research purposes only. This is **not an official source** of Maryland law and **not legal advice**, and using it does not create an attorney-client relationship.
>
> It contains the text of the Maryland Constitution, statutes, and regulations (COMAR), plus published
> Opinions of the Attorney General from 1993 onward. AG opinions are the Attorney General's legal advice: they are
> persuasive but **not binding** on courts, and later legislation or court decisions may supersede them.
>
> It does **not** include case law, and courts may interpret the law differently than its text or the Attorney
> General suggests. If case law is added from CourtListener, treat those cases as a starting point, not a complete
> or verified review, and check that they are still good law.
>
> The text may be incomplete or out of date (see `maryland-law/SOURCES.md` for the data version) and may contain conversion or
> OCR errors. Verify against the official source linked from each section, and consult a licensed Maryland
> attorney or the responsible agency for advice about a specific situation.

## Using the skill

This skill is built for **CLI coding agents** that can read files and run shell commands (Claude Code,
Codex CLI, Gemini CLI, etc.). It is ~4,300 Markdown files / ~134 MB, which is intentional: small
per-title and per-chapter files are easy to grep and make citations reliable. That is too large for
web-UI skill uploads (claude.ai caps skills at 30 MB uncompressed; Gemini caps the file count).

Install it by putting the `maryland-law/` folder in your agent's skills directory, e.g. for Claude Code:

```bash
# from a release
curl -L -o /tmp/maryland-law.skill https://github.com/Maryland-State-Innovation-Team/Maryland-Law-Skill/releases/latest/download/maryland-law.skill
unzip -o /tmp/maryland-law.skill -d ~/.claude/skills/

# or from a clone (keeps updating with git pull)
git clone https://github.com/Maryland-State-Innovation-Team/Maryland-Law-Skill.git
ln -s "$PWD/Maryland-Law-Skill/maryland-law" ~/.claude/skills/maryland-law
```

Agents are told how to use it in [`maryland-law/SKILL.md`](maryland-law/SKILL.md) and
[`maryland-law/references/search-guide.md`](maryland-law/references/search-guide.md). You can also use
the helper directly:

```bash
cd maryland-law
python scripts/mdlaw.py search "security deposit" --scope statute
python scripts/mdlaw.py get "RP 8-203"
python scripts/mdlaw.py get "COMAR 10.15.03.09"
python scripts/mdlaw.py toc "Labor and Employment" 3
grep -i "child care" regs/INDEX.md
```

### Case law (optional)

The skill contains no court decisions. Agents that also have the free
[CourtListener MCP](https://wiki.free.law/c/courtlistener/help/api/mcp/using-the-courtlistener-mcp-in-claude-chatgpt-and-other-ai-assistants)
from the non-profit [Free Law Project](https://free.law/) connected are told how to use it to find Maryland
appellate decisions interpreting a provision and to verify citations
([`references/case-law.md`](maryland-law/references/case-law.md)). Free CourtListener accounts are limited to
5 requests/minute, 50/hour and 125/day ([API docs](https://wiki.free.law/c/courtlistener/help/api/rest/v4/overview));
see Free Law Project's [membership page](https://free.law/membership/) for higher limits.

## How the data is built

| Step | Script |
|---|---|
| Enumerate every Code/Constitution article and section through the MGA site's JSON API (`/api/Laws/GetSections`), download each section's HTML (`/Laws/StatuteText`), cache the text fragment in `sources/mgaleg/` | [`tools/fetch_statutes.py`](tools/fetch_statutes.py) |
| Convert cached HTML to Markdown (one file per title; nesting kept as indentation; quotes/dashes normalized) | [`tools/build_statutes.py`](tools/build_statutes.py) |
| Shallow-clone `maryland-dsd/law-xml-codified` into `sources/` and convert COMAR XML to Markdown (one file per chapter, plus `regs/INDEX.md`) | [`tools/build_regs.py`](tools/build_regs.py) |
| Read the OAG's opinion catalog (the public SharePoint list behind its search page), download new opinion PDFs one at a time with a 20-second delay (stops at the first rate-limit response), and extract text with `pdftotext` into one file per year plus `oag_opinions/INDEX.md` | [`tools/fetch_oag.py`](tools/fetch_oag.py), [`tools/build_oag.py`](tools/build_oag.py) |
| Run everything and write `maryland-law/SOURCES.md` | [`tools/refresh.py`](tools/refresh.py) |
| Validate the skill against the spec and zip it into `dist/maryland-law.skill` | [`tools/package_skill.py`](tools/package_skill.py) |

Why these choices:

- **HTML instead of the per-article PDFs** for statutes: the HTML gives clean paragraph breaks and
  indentation that encodes the `(a) > (1) > (i)` nesting, while the PDFs are hard-wrapped with page
  furniture. It's ~40,000 requests (about 45 minutes at 5 concurrent requests).
- **COMAR from the `current-cc-by-nc-sa` branch of `law-xml-codified`.** regs.maryland.gov asks not to be
  scraped and points to DSD's GitHub repositories for bulk data. The repository's *default* branch is an
  old snapshot (October 2026); DSD publishes the latest codified text to `current-cc-by-nc-sa`
  (`trailing-180-days-cc0` is the public-domain copy, 180 days behind). The build also reads Maryland
  Register issues from `law-xml` and writes `regs/PENDING.md`, listing any amendments effective after the
  codified snapshot's as-of date, so a publishing lag is visible rather than silent.
- **`law-xml-codified` instead of `law-xml`** for COMAR: `law-xml` holds the base code plus Maryland
  Register issues as *unapplied* amendment instructions; `law-xml-codified` is the same publisher's
  output with those amendments applied, which is what regs.maryland.gov displays.

```bash
pip install -r requirements.txt   # plus poppler-utils (pdftotext) for AG opinions
python tools/refresh.py            # full refresh (network)
python tools/refresh.py --no-fetch # rebuild Markdown from cached sources
python tools/package_skill.py      # -> dist/maryland-law.skill
python -m pytest tests/            # unit tests
```

### Automatic updates

[`.github/workflows/refresh.yml`](.github/workflows/refresh.yml) runs on the 1st of each month (or on
demand from the Actions tab). It re-downloads and rebuilds the data, and **only if the law text changed**
it opens a pull request from the `data-refresh` branch (or updates the open one) for review.

Releases are published manually: after merging a refresh PR, run
[`.github/workflows/release.yml`](.github/workflows/release.yml) (Actions > *Publish release* > *Run
workflow*). It packages `maryland-law.skill` and publishes a release tagged with the data version from
`maryland-law/SOURCES.md` (`vYYYY.MM.DD`), refusing to overwrite an existing release. To ship skill or
tooling changes without new data, enter a *revision* number when running it (e.g. `1` publishes
`vYYYY.MM.DD.1` with the same data).

For the refresh workflow to open PRs, enable *Settings > Actions > General > Workflow permissions >
Allow GitHub Actions to create and approve pull requests*.

## Evaluation

[`evals/`](evals) contains a set of realistic questions from Maryland residents and agency staff with
the provisions that answer them, a retrieval benchmark for the search tool
(`python evals/run_search_eval.py`), and notes from agent runs that were used to tune the search guidance.

## Licensing

- Code and documentation in this repository: [MIT](LICENSE).
- Maryland Constitution and Annotated Code text: published by the Maryland General Assembly /
  Department of Legislative Services (mgaleg.maryland.gov).
- COMAR text: © State of Maryland, licensed [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/),
  dedicated to the public domain (CC0) 180 days after publication, per the
  [Division of State Documents](https://github.com/maryland-dsd/law-xml-codified). The COMAR portion of
  the `.skill` file is therefore for **non-commercial** use with attribution and share-alike.

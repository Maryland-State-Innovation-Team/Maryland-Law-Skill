# Maryland Law Skill

An [Agent Skills](https://agentskills.io/)-compliant skill that gives AI agents the full text of
Maryland law, plus guidance and a small search/citation tool for finding, quoting, and citing it:

| Folder | Contents | Official source |
|---|---|---|
| [`maryland-law/constitution/`](maryland-law/constitution) | Constitution of Maryland and Declaration of Rights (one file) | [Maryland General Assembly](https://mgaleg.maryland.gov/mgawebsite/Laws/Statutes) |
| [`maryland-law/statute/`](maryland-law/statute) | Annotated Code of Maryland (all 36 articles, ~40,000 sections; one file per article) | [Maryland General Assembly](https://mgaleg.maryland.gov/mgawebsite/Laws/Statutes) |
| [`maryland-law/regs/`](maryland-law/regs) | Code of Maryland Regulations (COMAR), including Executive Orders (one file per title) | [Division of State Documents](https://regs.maryland.gov/) via [maryland-dsd/law-xml-codified](https://github.com/maryland-dsd/law-xml-codified) |

Every section in the data is a Markdown `##` heading with its citation, followed by a `Source:` link
to the official page for that section. Files are deliberately few and large (about 80 files, ~29 MB
zipped) to fit skill-upload limits; `INDEX.md` files give the line where each title/article/chapter starts.

> [!IMPORTANT]
> **Disclaimer.** This project is for **research purposes only**. It is **not an official source of
> Maryland law** and **not legal advice**. It contains only the text of the constitution, statutes, and
> regulations; it does **not** account for case law, court decisions, Attorney General opinions, or any
> judicial or agency interpretation of the law. The text may be incomplete or out of date and may contain
> conversion errors. Always verify against the official sources linked from each section, and consult a
> licensed Maryland attorney or the responsible agency for advice about a specific situation. Use of this
> project does not create an attorney-client relationship.

## Using the skill

Download `maryland-law.skill` from the [latest release](../../releases/latest) and upload/install it in
an agent that supports Agent Skills (for example Claude: *Settings > Capabilities > Skills*), or copy
the [`maryland-law/`](maryland-law) folder into your agent's skills directory (e.g. `~/.claude/skills/`).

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

## How the data is built

| Step | Script |
|---|---|
| Enumerate every Code/Constitution article and section through the MGA site's JSON API (`/api/Laws/GetSections`), download each section's HTML (`/Laws/StatuteText`), cache the text fragment in `sources/mgaleg/` | [`tools/fetch_statutes.py`](tools/fetch_statutes.py) |
| Convert cached HTML to Markdown (one file per article; nesting kept as indentation; quotes/dashes normalized) | [`tools/build_statutes.py`](tools/build_statutes.py) |
| Shallow-clone `maryland-dsd/law-xml-codified` into `sources/` and convert COMAR XML to Markdown (one file per COMAR title, plus `regs/INDEX.md` with the line of every chapter) | [`tools/build_regs.py`](tools/build_regs.py) |
| Run everything and write `maryland-law/SOURCES.md` | [`tools/refresh.py`](tools/refresh.py) |
| Validate the skill against the spec and zip it into `dist/maryland-law.skill` | [`tools/package_skill.py`](tools/package_skill.py) |

Why these choices:

- **HTML instead of the per-article PDFs** for statutes: the HTML gives clean paragraph breaks and
  indentation that encodes the `(a) > (1) > (i)` nesting, while the PDFs are hard-wrapped with page
  furniture. It's ~40,000 requests (about 45 minutes at 5 concurrent requests).
- **`law-xml-codified` instead of `law-xml`** for COMAR: `law-xml` holds the base code plus Maryland
  Register issues as *unapplied* amendment instructions; `law-xml-codified` is the same publisher's
  output with those amendments applied, which is what regs.maryland.gov displays.

```bash
pip install -r requirements.txt
python tools/refresh.py            # full refresh (network)
python tools/refresh.py --no-fetch # rebuild Markdown from cached sources
python tools/package_skill.py      # -> dist/maryland-law.skill
python -m pytest tests/            # unit tests
```

### Automatic updates

[`.github/workflows/refresh.yml`](.github/workflows/refresh.yml) runs on the 1st of each month (or on
demand). It rebuilds the data, and **only if the law text changed** it commits the update and publishes a
release tagged `vYYYY.MM.DD` with `maryland-law.skill` attached. The workflow refuses to publish more
than one release per calendar month unless run manually with `force`.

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

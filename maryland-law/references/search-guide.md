# Search guide for Maryland law

Read this when a question is not answered by the first search, or when you are unsure which article
or COMAR title to look in.

## 1. Where does the answer live?

| If the question is about... | Look first in | Then |
|---|---|---|
| A right, duty, prohibition, crime, penalty, tax rate, deadline, eligibility rule set by law | `statute/` | `regs/` for agency details |
| How an agency implements a program: forms, fees, procedures, standards, inspections, licensing details, ratios, temperatures | `regs/` (grep `regs/INDEX.md`) | the statute cited in the chapter's `Authority:` line |
| Structure of government, elections, courts, home rule, fundamental rights | `constitution/` | `statute/state-government/`, `election-law/`, `local-government/`, `courts-and-judicial-proceedings/` |
| How the Attorney General has interpreted a law; whether an agency or county may do something; conflicts between laws | `oag_opinions/` (`mdlaw.py cites "<section>"`, or grep `oag_opinions/INDEX.md` summaries) - advisory, not binding | the statute/regulation itself |
| Governor's executive orders | `regs/01-executive-department/01.01-executive-orders/` (one file per year) | |

COMAR chapters begin with `Authority:` naming the statute they implement - follow it to the statute,
and conversely search `regs/` for a statute number (e.g. `grep -rln "8-203" regs/`) to find implementing rules.

## 2. Topic map: everyday words -> Code article (folder) and COMAR title

| Topic | Code article (`statute/...`) | COMAR title (`regs/...`) |
|---|---|---|
| Landlord/tenant, security deposits, eviction, leases, rent, HOAs, condos, deeds, foreclosure | `real-property` (Title 8 landlord-tenant; 8A mobile homes; 11 condos; 11B HOAs; 7 foreclosure; 14 misc.) | 05 Housing & Community Dev. |
| Wages, minimum wage, overtime, sick leave, unemployment, workers' comp, workplace safety | `labor-and-employment` (Title 3 wages/leave; 8 unemployment; 9 workers' comp; 5 MOSH) | 09 Labor (09.12 labor & industry; 09.32 UI) |
| Crimes, penalties, weapons offenses, drugs, theft, assault | `criminal-law` | 12 Public Safety & Corr. Services |
| Arrest, bail, expungement, sentencing, victims' rights, criminal records | `criminal-procedure` | 12 |
| Lawsuits, statutes of limitations, court jurisdiction, small claims, juries, wiretapping/recording, evidence | `courts-and-judicial-proceedings` (Title 5 limitations; 4 District Court; 10 evidence/wiretap; 3 juvenile & civil) | 28 Office of Admin. Hearings |
| Marriage, divorce, custody, child support, adoption, domestic violence, child abuse reporting | `family-law` | 07 Human Services |
| Wills, estates, probate, trusts, guardianship, powers of attorney | `estates-and-trusts` (Title 4 wills; 5-8 administration; 13 guardianship; 17 powers of attorney) | |
| Driving, licenses, DUI, traffic rules, vehicle registration, child car seats, phones while driving | `transportation` (Title 16 licenses; 21 rules of the road; 22 equipment; 13 titling) | 11 Transportation (MVA 11.11-11.23) |
| Guns (permits, sales, registration), police, fire, building codes, emergency management | `public-safety` (Title 5 firearms; 12 building codes; 3 law enforcement) | 29 State Police; 09.12.51 building standards |
| Health care, hospitals, Medicaid, mental health, vital records, public health, food safety, smoking | `health-general` | 10 Health (10.09 Medicaid; 10.15 food; 10.21-10.22 behavioral health) |
| Licensed health professions (doctors, nurses, pharmacists, dentists...) | `health-occupations` | 10.10-10.68 boards |
| Licensed trades/professions (contractors, real estate, cosmetology, accountants, electricians...) | `business-occupations-and-professions`, `business-regulation` (home improvement is Bus. Reg. Title 8) | 09 Labor boards |
| Consumer protection, debt collection, credit, contracts, UCC, sales | `commercial-law` (Title 13 Consumer Protection Act; 14-201 ff. Consumer Debt Collection Act; 12 credit; 2 UCC sales) - collection agency licensing is `business-regulation` Title 7 | 02 Attorney General |
| Banks, mortgage lenders, money transmitters | `financial-institutions` | 09.03 Financial Regulation |
| Insurance, health insurance mandates, claims | `insurance` | 31 Insurance Administration |
| Schools, teachers, compulsory attendance, higher education, school discipline | `education` | 13A State Board of Ed.; 13B Higher Ed. |
| Child care centers, family child care | `education` (Title 9.5) | 13A.15-13A.18 |
| Elections, voter registration, campaign finance, petitions | `election-law` | 33 State Board of Elections |
| Environment: air, water, stormwater, wetlands, lead paint, waste, wells, septic | `environment` (Title 4 water/stormwater; 6 lead; 9 water supply/sewage; 2 air) | 26 Environment (26.04.02-.03 septic/on-site sewage; 26.16 lead; 26.17 water mgmt/stormwater) |
| Fishing, hunting, boating, forests, parks, Chesapeake Bay Critical Area | `natural-resources` (Title 8 waters/critical area) | 08 Natural Resources; 27 Critical Area Commission |
| Farming, pesticides, animals, veterinarians, spay/neuter | `agriculture` | 15 Agriculture |
| Alcohol, cannabis licensing | `alcoholic-beverages-and-cannabis` (cannabis: Title 36) | 14.17 Cannabis Admin.; 03.02 |
| Tobacco and vapes (sales age, retailer licensing) | `criminal-law` Title 10 (§ 10-107); `business-regulation` Title 16.7; `health-general` § 24-305 | 03.02.02 tobacco tax; indoor smoking bans 10.19.04, 09.12.23 |
| Cannabis possession (criminal/civil) | `criminal-law` (§ 5-601, 5-601.1) | |
| Income tax, sales tax, estate/inheritance tax | `tax-general` (Title 10 income; 11 sales; 7 estate/inheritance) | 03 Comptroller |
| Property tax, assessments, homestead credit, tax sales | `tax-property` | 18 Assessments & Taxation |
| Public records (MPIA), open meetings, ethics, financial disclosure, notaries | `general-provisions` (Title 4 PIA; 3 Open Meetings; 5 Ethics); `state-government` (Title 18 notaries) | 19A Ethics; 14.02 Open Meetings Compliance Bd.; 01.02.08 notaries |
| State agencies, administrative procedure (APA, contested cases), regulations, state employees | `state-government` (Title 10 APA), `state-personnel-and-pensions` | 17 Budget & Mgmt; 28 OAH |
| State procurement, contracts, budgets, grants | `state-finance-and-procurement` (Titles 11-19 procurement) | 21 State Procurement Regulations |
| Counties, municipalities, local taxes, zoning and planning | `local-government`, `land-use`; constitutional home rule: Art. XI-A (charter counties), XI-E (municipalities), XI-F (code counties) | 34 Planning |
| Utilities, electricity, gas, telecom, PSC | `public-utilities` | 20 Public Service Commission |
| Housing programs, affordable housing | `housing-and-community-development` | 05 |
| Social services, SNAP/TCA, child welfare, foster care | `human-services` | 07 Human Services |
| Corporations, LLCs, nonprofits, partnerships | `corporations-and-associations` | 18 (SDAT charter filings) |
| Prisons, parole, probation | `correctional-services` | 12 |
| Economic development, tax credits for business | `economic-development` | 24 Commerce |
| Veterans, aging | `state-government`, `human-services` | 35 Veterans; 32 Aging |
| Lottery, gaming, sports wagering | `state-government` (Title 9), `alcoholic-beverages-and-cannabis` | 36 Lottery & Gaming |

## 3. Search tactics that work

- **Use statutory words, not everyday words.** "sick leave" -> `earned sick and safe leave`; "cell phone" ->
  `handheld telephone` (texting: `text messaging`); "my landlord punished me for complaining" ->
  `retaliatory action`; "mandated reporter" -> `reason to believe` `abuse or neglect`; "ID" -> `identification card`;
  "permit to carry" -> `wear, carry, or transport a handgun`; "records request" -> `custodian` `application`;
  "late fee" -> `penalty for the late payment`; "vape" -> `electronic smoking device`; "septic" ->
  `on-site sewage disposal` / `percolation`; "dog bite" -> `owner of a dog` `rebuttable presumption`;
  "final paycheck" -> `termination of employment` `wages due`; "fired/laid off" -> `discharge`; "drunk driving" -> `under the influence of alcohol per se`;
  "sue" -> `civil action`; "landlord keeps my deposit" -> `security deposit`; "fired" -> `discharge`;
  "kids" -> `minor` / `child`; "car" -> `motor vehicle`; "cops" -> `law enforcement officer`; "gun" ->
  `firearm` / `handgun`; "public records request" -> `custodian` `public record` `inspect`; "weed" ->
  `cannabis` (older text: `marijuana`); "pot shop" -> `dispensary`; "drunk" -> `alcohol concentration`;
  "deadline" -> `within N days` / `not later than`.
- **Symbols and number formats.** Temperatures are written `135°F` (grep `135`, not "135 degrees"). Money is
  `$5,000`; percentages `6%` - but some rates are written in cents or brackets ("6 cents for each exact
  dollar"), and older text spells numbers out ("three years", "thirty years").
- **Search phrases, not sentences.** `mdlaw.py search` ranks by rare words and adjacent-word phrases;
  remove filler words. Two to four distinctive terms beat a full question.
- **Generic words rank poorly.** Queries made only of common words match long sections that use
  them everywhere (interstate compacts, omnibus fund sections), and the right answer may not rank. Add a
  distinctive term, scope with `--in`, or switch to `grep -rn -i` inside the likely article or
  `mdlaw.py defs "<term>"`.
- **Narrow early**: `--scope statute` or `--in real-property` (any path fragment works: `--in regs/26-`,
  `--in 10.15.03`). Regulations are numerous and repetitive; scoping to `statute` first usually finds
  the controlling rule faster.
- **Grep for exact numbers and phrases**: `grep -rn "45 days" statute/real-property/`,
  `grep -rn -i "per se" statute/transportation/title-21.md`. Numbers in the text are written as digits
  ("45 days", "$5,000", "0.08") except some older text ("three years").
- **Grep the COMAR index** (`regs/INDEX.md`) for agency programs: it holds every chapter heading,
  e.g. `grep -i "food service\|swimming pool" regs/INDEX.md`. Scope by title so other agencies'
  look-alike chapters don't crowd the output: `grep -i sewage regs/INDEX.md | grep "^- 26\."`.
- **Finding regulations that implement a statute**: COMAR writes citations without a space (`§10-213(f)`)
  and often paraphrases instead of citing, so try `grep -rn "10-208" regs/28-*/` and the chapter's
  `Authority:` line, then fall back to `toc` of the likely chapter.
- **Use definitions sections.** Most subtitles start with `In this subtitle the following words have the
  meanings indicated.` Use `mdlaw.py defs "security deposit"`, or grep unanchored (definitions are indented
  and numbered): `grep -rn -i '"security deposit" means' statute/`. Operative numbers often live in a
  definition (e.g. a "personal use amount"), and some articles keep definitions in a separate title
  (Transportation Title 11 defines terms used in the Vehicle Law; Criminal Law § 5-101 for drug terms).
- **Outline unfamiliar territory**: `mdlaw.py toc real-property 8` shows the first line of every section;
  `mdlaw.py toc "TP 14-833"` outlines one long section's subsections (`--depth 2` for more), which beats
  printing 200 lines. Some sections are mostly tables (e.g. the child support schedule in FL § 12-204) -
  outline them and `get` the subsection you need.
- **Follow cross-references** ("as defined in § 9-101 of the State Government Article") with
  `mdlaw.py get "State Government § 9-101"`.

## 4. Reading and answering pitfalls

- **Map a grep hit to a citation** with `mdlaw.py where FILE:LINE` rather than scrolling for headings.
- **General rule vs. special case.** The top search hit may be a narrow rule ("This section applies to an
  application ... in the resource conservation area") rather than the general one. Check the neighboring
  sections and the subtitle's first sections before answering with a number.
- **Penalties often live elsewhere**: Transportation Title 27 for Vehicle Law violations; Criminal Law for
  crimes such as failing to report child abuse. Search for the section number:
  `grep -rn "5-704 of the Family Law" statute/`.
- **Provisions move; follow the words, not the number.** Older sources (AG opinions, Executive Orders,
  COMAR cross-references) cite sections that have since been renumbered, relettered, or moved:
  - If a cited section's current text has nothing to do with the topic, the provision probably moved and
    the number was reused. Grep the current Code for a distinctive phrase the source quotes
    (`grep -rln "<phrase quoted in the source>" statute/`) to find where the language lives now, and
    cite the current location.
  - Subsection letters shift when definitions are added or repealed, so an older source's subsection
    letter may now point to a different definition. Match a definition by its defined term -
    `mdlaw.py defs "<term>"` - not by the old letter.
  - Say in the answer when the source's citation no longer matches current numbering.
- **COMAR can be stale.** If a regulation imposes something the current statute no longer requires (or
  conflicts with it), the statute controls; point this out and note the regulation's `History:` date.
- **Know when to stop.** The data has no agency guidance, forms, FAQs, or manuals. If two targeted
  searches find nothing, say the law text doesn't specify and refer the user to the agency.

- Read the **entire section**, including exceptions ("Except as provided in subsection (c)..."),
  applicability ("This section does not apply to..."), and effective/termination notes
  (`IN EFFECT`, `// EFFECTIVE UNTIL ... //`). `Status: IN EFFECT` marks the version in force today. When a change
  is already enacted, the **future version follows in the same section** under a line like
  `### Version: § 10-110 // EFFECTIVE SEPTEMBER 30, 2030 PER CHAPTER 181 OF 2025 //`. Quote the current
  version and mention the scheduled change. Pinpoint `get` returns the current version only.
- Check whether a **county or municipal** rule may also apply (e.g. Montgomery County and Baltimore City
  have their own landlord-tenant and minimum wage laws). This data has state law only.
- Statutes often authorize amounts that change by schedule (e.g. minimum wage, fees indexed to
  inflation); quote the schedule and note the date context.
- `EMERGENCY REGULATION` sections are temporary - report the expiration in the Emergency Action note.
- A regulation's history line (`History: Effective date: ...`) shows when it last changed.
- Do **not** present the text as the final word: courts interpret statutes, and later bills may have
  changed them. Always attach the Source URL and the disclaimer.

## 5. Answer template

```
**Short answer:** <one or two sentences>

**What the law says:**
- Md. Code Ann., Real Prop. § 8-203(e)(1): "<quoted operative language>"
  Source: https://mgaleg.maryland.gov/mgawebsite/Laws/StatuteText?article=grp&section=8-203&enactments=false
- COMAR 05.xx.xx.xx ...  Source: https://regs.maryland.gov/us/md/exec/comar/...

**Notes / limits:** <exceptions, local laws, effective dates>

_This is research based on an unofficial copy of Maryland law and Attorney General opinions (data version
YYYY.MM.DD), not legal advice. AG opinions are advisory, not binding. It does not include case law [or: case law
cited above is from CourtListener and is not a complete review]. Verify at the source links and consult a
Maryland attorney or the responsible agency for your situation._
```

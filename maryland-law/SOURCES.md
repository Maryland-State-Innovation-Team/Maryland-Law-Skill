# Data sources and version

Data version: **2026.12.11**

| Folder | What | Source of truth | Retrieved | Units |
|---|---|---|---|---|
| `constitution/` | Constitution of Maryland and Declaration of Rights | Maryland General Assembly, <https://mgaleg.maryland.gov/mgawebsite/Laws/Statutes> (article codes `c0`-`c20`) | 2026-12-08 | 304 sections |
| `statute/` | Annotated Code of Maryland (all 36 articles) | Maryland General Assembly, <https://mgaleg.maryland.gov/mgawebsite/Laws/Statutes> | 2026-12-08 | 40053 sections |
| `regs/` | Code of Maryland Regulations (COMAR), incl. Executive Orders (COMAR 01.01) | Maryland Division of State Documents, <https://regs.maryland.gov/> via <https://github.com/maryland-dsd/law-xml-codified/tree/current-cc-by-nc-sa> (commit `d4e6050e72dc66a10e1737c0c0708a60393db677`) - **codified text as of 2026-12-04** | 2026-12-08 | 29767 regulations |
| `oag_opinions/` | Opinions of the Attorney General of Maryland, 1993-present (published and unpublished) | Office of the Attorney General, <https://oag.maryland.gov/resources-info/Pages/search-opinions.aspx> (text extracted from the official PDFs) | 2026-12-11 | 601 opinions |

Every section in these folders carries its own `Source:` URL pointing to the official page.

**COMAR currency:** the codified COMAR text is current as of **2026-12-04**. Maryland Register issues effective
after that date that are not reflected here: **0** - see `regs/PENDING.md` (built from
<https://github.com/maryland-dsd/law-xml>); `scripts/mdlaw.py` warns when you open an affected chapter.

## Licensing of the data

- Statutes and Constitution: published by the Maryland General Assembly / Department of Legislative Services.
  The text of the law is not subject to copyright; follow mgaleg.maryland.gov terms of use.
- COMAR: "licensed under the CC BY-NC-SA 4.0 license with copyright held by the State of Maryland ...
  will be dedicated to the public domain under the CC0 1.0 license 180 days after publication."
  (from the maryland-dsd/law-xml-codified repository). Non-commercial use, attribution, share-alike.

## Known gaps

- Statute text reflects the MGA website on the retrieval date ("enactments=false": current law, not
  enactments with future effective dates). Sections marked `Status: TEXT NOT AVAILABLE` returned
  "File Not Found" on the MGA site at build time.
- The MGA HTML does not include title/subtitle names or section catchlines for statutes.
- COMAR lags the Maryland Register by the time it takes DSD to publish codified text (see above).
- COMAR tables are flattened to Markdown tables; images and PDF attachments are linked, not included.
- AG opinions: text is machine-extracted from PDFs (some 1990s PDFs are scanned with OCR); footnotes are
  inline as "[Footnote N]"; opinions before 1993 (bound volumes 1-77) are not included.
- AG opinions: text is machine-extracted from the official PDFs (some 1990s PDFs are scans with OCR text);
  footnotes appear inline as "[Footnote N]"; opinions before 1993 (bound volumes 1-77) are not included.
  19 scanned attachments to 2008 opinions (correspondence, earlier advice letters) were OCR'd with tesseract
  and appear as "### Attachment to ..." blocks; OCR text may contain errors.
  Opinions are advisory, not binding, and may be outdated by later law.
- No case law, local (county/municipal) codes, or session laws.

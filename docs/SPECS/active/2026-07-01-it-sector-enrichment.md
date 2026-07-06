# IT Sector Enrichment Implementation Plan

**Goal:** Add an evidence-labelled IT/technology filter to the sponsor browser using Companies House SIC data with a conservative keyword fallback.

**Architecture:** Preserve the government sponsor CSV unchanged. A standalone streaming builder reads the official monthly Companies House ZIP without extracting it, retains exact normalized sponsor-name candidates, resolves them using registered-office town where possible, and writes a small derived enrichment CSV. The Streamlit app optionally joins that artifact by sponsor organisation and town.

**Tech stack:** Python 3.11 standard library, pandas, Streamlit, Companies House monthly company data and condensed SIC list.

## Classification contract

- `IT & Technology (Companies House SIC)`: at least one matched company SIC code is in the documented IT/technology code set.
- `Possible IT (name keyword)`: no qualifying SIC evidence is available, but the sponsor name contains a conservative technology keyword.
- `Not identified as IT`: a Companies House match exists but no configured IT SIC code or name keyword is present.
- `Not matched to Companies House`: no unambiguous company-name match exists and no technology keyword is present.

These labels describe the organisation's apparent business activity, not the occupation of every vacancy.

## Matching contract

- Normalize Unicode, case, ampersands, punctuation, and whitespace for matching only.
- `High`: exact normalized company name plus exact normalized town.
- `Medium`: exact normalized company name with a single Companies House candidate but a different or blank town.
- `Ambiguous`: multiple exact-name candidates without one town match; do not select a company record.
- Public bodies, universities, charities, overseas entities, and trading names may remain unmatched.

## Tasks

1. Add failing unit tests for name normalization, SIC extraction/classification, keyword fallback, candidate resolution, and sponsor enrichment joins.
2. Implement pure enrichment functions and make the tests pass.
3. Implement a CLI builder that streams a Companies House ZIP and emits only derived sponsor matches.
4. Generate `data/sponsor_company_sectors.csv` from the June 2026 official snapshot.
5. Add dashboard filters, evidence/source columns, and explanatory copy.
6. Verify tests, compilation, dependency integrity, output schema, classification counts, and Streamlit rendering.

## Source and update policy

- Companies House snapshot: June 2026 free company data product.
- SIC definitions: official Companies House condensed SIC list.
- Rebuild the derived file when either the sponsor register or Companies House snapshot changes.
- Display source date, confidence, company number, and SIC codes so matches remain auditable.

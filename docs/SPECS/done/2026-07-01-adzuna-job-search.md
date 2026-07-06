# Adzuna Job Search Implementation Plan

**Goal:** Add a UK technology-jobs page that searches Adzuna, filters salary and recency, and identifies exact or conservative licensed-sponsor name matches.

**Architecture:** Keep provider access in a standalone `adzuna_jobs.py` module with injected HTTP transport for deterministic tests. Add a Streamlit multipage screen under `pages/` that calls the API only after an explicit search action and retains results in session state. Load credentials from environment variables or Streamlit secrets and never include them in logs, errors, URLs shown to users, cached artifacts, or tracked files.

**Tech stack:** Python 3.11 standard library HTTP/JSON, pandas, Streamlit, Adzuna Jobs API.

## Data contract

For each vacancy retain provider ID, title, employer, location, creation timestamp, description snippet, redirect URL, category, contract type/time, salary minimum/maximum, and Adzuna's salary-prediction flag. Derived fields include salary display, sponsor organisation, and sponsor-match confidence.

## Matching contract

- `High`: one exact normalized employer/sponsor name match.
- `Medium`: one unique match after removing a conservative terminal legal suffix such as Ltd, Limited, PLC, or LLP.
- `Ambiguous`: multiple sponsors share the same normalized match key.
- `Unmatched`: no sponsor name match.

A match means the employer name appears in the sponsor register. It does not prove that the vacancy is sponsorable.

## Tasks

1. Add failing tests for credential redaction, request validation, response parsing, API error sanitization, salary filtering, and sponsor-name matching.
2. Implement the minimal provider client and pure matching/filtering functions.
3. Add the Jobs page with keywords, location, recency, salary, contract and sponsor-match filters.
4. Display job source, salary provenance, last fetch time, sponsor confidence, and direct Adzuna redirect links.
5. Add a safe secrets example and local/Streamlit Cloud setup documentation.
6. Run all tests, compilation, dependency checks, and Streamlit render tests without real credentials.

## Deferred

- Live employee headcount: Companies House accounts data is historical/incomplete; commercial enrichment requires a separate provider decision.
- LinkedIn API integration: its restricted Job Posting API publishes jobs and is not a general vacancy-search API.
- Automatic applications or resume transmission.

# Sponsor Browser Implementation Plan

**Goal:** Build a small local web interface for navigating the UK Worker and Temporary Worker sponsor register.

**Architecture:** Keep CSV loading and filtering in a testable Python module. Use a single Streamlit page as a thin presentation layer, with cached loading and client-triggered CSV export. Treat each CSV row as a sponsor-route record and never describe it as a vacancy or verified industry classification.

**Tech stack:** Python 3.11, pandas, Streamlit, standard-library unittest.

## Verified problem statement

The source contains 142,144 rows and 126,521 normalized organisation names. Its five fields are organisation name, town/city, county, sponsor type/rating, and immigration route. It does not contain vacancies, occupations, industries, or company websites.

The MVP must:

- normalize surrounding whitespace without altering source meaning;
- search organisation and location text case-insensitively;
- filter by sponsor route, type/rating, town/city, and county;
- sort and paginate results;
- export the full filtered result set;
- provide a labelled web-search URL for an organisation, not an invented official domain;
- explain that register presence does not prove a current vacancy or willingness to sponsor a particular applicant.

## Task 1: Data behavior

1. Add focused failing tests for schema validation, normalization, search, multi-select filters, sorting, pagination, and safe search URLs.
2. Run the tests and confirm failure because the module does not exist.
3. Implement only the data functions required by the tests.
4. Run the tests and confirm they pass.

## Task 2: Streamlit page

1. Add a Streamlit AppTest smoke test for the page module.
2. Build the page with a search field, sidebar filters, sort controls, page controls, metrics, results table, disclaimer, website-search links, and filtered CSV download.
3. Keep filter options derived from the cleaned source data and cache the load operation.

## Task 3: Verification and documentation

1. Run the complete automated test suite.
2. Start Streamlit against the supplied CSV and verify initial rendering, search, filtering, pagination, and download availability in a browser.
3. Update `docs/CURRENT/STATUS.md`, `ARCHITECTURE.md`, and `ROADMAP.md` to match the running project.
4. Record exact setup and run commands in `README.md`.

## Constraints

- Do not classify organisations as IT companies from their names in this MVP.
- Do not scrape or claim official websites.
- Do not add resume storage, job applications, or personal data handling yet.
- There is currently no Git repository, so commit steps are unavailable.

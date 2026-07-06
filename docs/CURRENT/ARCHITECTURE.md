# Architecture

## Runtime

- `app.py` is a single-page Streamlit interface.
- `sponsor_data.py` owns CSV schema validation, text normalization, filtering, sorting, pagination, and search-URL construction.
- `sponsor_data.py` also builds a case-insensitive, deduplicated organisation index and ranks autocomplete matches.
- `sector_enrichment.py` normalizes company names, streams Companies House ZIP data, resolves exact-name candidates with town-based confidence, classifies configured IT SIC codes, and joins evidence to sponsor-route rows.
- `scripts/build_sector_enrichment.py` creates the derived `data/sponsor_company_sectors.csv` artifact without extracting the Companies House source ZIP.
- `adzuna_jobs.py` validates and calls the Adzuna search endpoint, parses salary provenance, filters jobs, and performs conservative sponsor-name matching. Provider credentials have a redacted representation and are excluded from user-facing errors.
- `pages/2_Jobs.py` is an explicit-action job search screen. It stores fetched results in the user's Streamlit session and does not call Adzuna during initial rendering or ordinary filter changes.
- `pages/3_Resume_Maker.py` is an explicit-action resume workflow. It keeps source text, provider credentials and generated files in Streamlit Session State and transmits text only after consent and a Generate action.
- `resume_extractor.py` validates bounded PDF, DOCX and TXT uploads and extracts text without OCR. DOCX extraction includes body text, tables, headers and footers.
- `openai_compatible.py` implements the configurable Chat Completions transport using bounded Requests HTTP, redacted configuration and sanitized errors.
- `resume_model.py` owns the untrusted-input prompt, response schema, source-evidence validation, numeric-claim checks and local ATS-readiness rubric.
- `resume_ats.py` derives the dashboard's JD coverage counts and ATS observations without changing candidate claims or pretending to reproduce a proprietary ATS.
- `resume_compare.py` performs punctuation-tolerant phrase matching and HTML-escapes all source/suggested text before adding green match markup. Unsupported and omitted requirement lists remain separate from resume claims.
- `resume_documents.py` creates deterministic, single-column DOCX and PDF output and verifies both formats by re-extracting their text.
- `resume_service.py` composes provider generation, validation, scoring, document creation and round-trip verification.
- Jobs-page widgets use temporary underscore-prefixed widget keys copied to durable `jobs_*` keys, preventing Streamlit's cross-page widget cleanup from resetting search state.
- The government CSV remains the source of truth and is loaded through Streamlit's data cache, keyed by path and modification time.
- The autocomplete index is cached using the same source path and modification time and sends only the top 10 matches to the browser.
- `SPONSOR_CSV` can select a replacement register without changing code.

## Data flow

1. Validate and load the required five CSV columns as text.
2. Trim surrounding whitespace while preserving one row per sponsor-route record.
3. Rank organisation autocomplete matches as exact, name prefix, word prefix, then substring; apply the selected or typed term and exact selected filters.
4. Stable-sort the full filtered result, paginate for display, and export the unpaginated filtered result.
5. Generate URL-encoded web searches for displayed organisations; never infer official domains.

## Resume generation

1. Validate the uploaded extension, compressed and expanded size limits, PDF encryption/page count, and extracted character count.
2. Keep extracted text in the user's session and require a job description, provider configuration and explicit transmission consent.
3. Combine the uploaded resume with optional user-verified achievement notes, then send bounded evidence text, the JD, optional user target title and an exact numeric-token allowlist to `/chat/completions` only when Generate is pressed. The response contract requires a categorized exhaustive JD requirement/evidence map.
4. Remove unsupported inferred experience-duration phrases from a deep copy, apply the user target title, and restore omitted supported hard/soft skills from the evidence map while preserving raw provider JSON. Then require exact evidence for summaries, skills, bullets and every requirement marked supported.
5. Keep unsupported requirements visible outside the resume, calculate the disclosed local rubric and ATS observations, and build monochrome single-column DOCX and PDF files.
6. Re-extract generated files and require core identity and section markers before exposing downloads; embed the same PDF bytes in the dashboard preview.

## Sector enrichment

1. Keep one derived key per sponsor organisation and town while preserving every route row in the dashboard.
2. Retain only exact normalized sponsor-name candidates while streaming the Companies House snapshot.
3. Prefer exact name plus town (`High` confidence); accept a unique exact-name record with a different town as `Medium`; reject unresolved multiple candidates as `Ambiguous`.
4. Classify configured technology SIC codes as Companies House evidence and conservative name-keyword matches as possible IT only.
5. Display the company number, SIC codes, source, and match confidence for auditing.

## Trust boundaries

- CSV schema and read failures are converted to user-facing errors.
- Sort columns and pagination inputs are validated in the data layer.
- User search text is treated as literal text, not a regular expression.
- Organisation and town values are URL-encoded before becoming search links.
- Adzuna credentials come from `ADZUNA_APP_ID`/`ADZUNA_APP_KEY` or `.streamlit/secrets.toml`; the real secrets file is ignored.
- Job query text, pagination, salary and recency inputs are length-, type- and range-validated before network access.
- Provider errors are sanitized so request URLs and API credentials cannot appear in the dashboard.
- Employer matching is ordered: exact normalized name (`High`), unique legal-suffix difference (`Medium`), guarded multi-token similarity (`Similar`), then ambiguous/unmatched. Similarity requires two meaningful compatible tokens, an 0.84 combined threshold, and a clear best-candidate margin.
- Resume uploads are size-, type-, archive- and page-limited; encrypted and textless PDFs are rejected rather than passed to the provider.
- Resume text and job descriptions are treated as untrusted prompt data. Model output must pass schema, exact-evidence and numeric-claim validation before document generation.
- Provider base URLs require HTTPS except for loopback development, reject embedded credentials/query/fragment components, and cap response size. API keys have redacted representations and are not logged.
- Provider connections use a 10-second connect ceiling and a user-selected 30–300 second response timeout; connect and read timeout failures are reported separately without exposing provider details.
- Comparison markup never interpolates raw resume/JD text into HTML: text and requirement labels are escaped before styled highlights or chips are emitted.

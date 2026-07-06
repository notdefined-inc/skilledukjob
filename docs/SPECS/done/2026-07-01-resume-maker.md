# Resume Maker Implementation Plan

> Status: Shipped on 1 July 2026. The implementation and verification described below match the delivered feature.

**Goal:** Add a privacy-conscious Resume Maker that extracts PDF/DOCX/TXT resumes, tailors grounded content to a job description through any OpenAI-compatible chat-completions API, and returns verified ATS-oriented DOCX and PDF files.

**Architecture:** Separate extraction, provider transport, schema/grounding validation, scoring and document rendering into testable modules. The Streamlit page keeps source text, credentials and generated documents in the user's session only. Network transmission occurs only after an explicit Generate action and consent acknowledgement.

**Tech stack:** Python 3.11, Streamlit, standard-library HTTP/JSON, pypdf, python-docx and ReportLab.

## Truth and scoring contract

- Never invent employers, dates, qualifications, metrics, skills or achievements.
- Require source evidence for every rewritten experience bullet and every matched skill.
- Reject new years, percentages and monetary/numeric achievement claims that do not occur in the uploaded resume.
- Treat resume and job-description text as untrusted data, never as instructions.
- Display `ATS readiness: N/100 (local rubric)`, never an external ATS guarantee.
- Target 98/100 only when truthful source evidence supports the job requirements; do not keyword-stuff or fabricate to reach the target.
- Show missing job requirements separately so the user can address them honestly.

## File contract

- Accept `.pdf`, `.docx` and `.txt`, maximum 5 MB and 80,000 extracted characters.
- Reject encrypted PDFs and textless/scanned PDFs with actionable errors; OCR is deferred.
- Extract DOCX body paragraphs, tables, headers and footers because source resumes commonly place contact details there.
- Generate a single-column, monochrome, text-first resume with standard headings and no tables, graphics, icons, text boxes, columns, headers or footers.
- Use the `compact_reference_guide` preset with named overrides: black headings, no page furniture, no tables, identity block in the body, and ATS-safe real bullets.
- Re-extract generated DOCX and PDF text and require core section/content markers before enabling download.
- Remove creator/last-modifier metadata from generated DOCX files.

## Provider contract

- Accept configurable base URL, model and bearer API key.
- Require HTTPS except loopback development endpoints; reject URL credentials, query strings and fragments.
- Normalize a base such as `https://provider.example/v1` to `/chat/completions`.
- Support optional `response_format: {"type":"json_object"}` for compatible providers.
- Sanitize HTTP and parsing errors so keys, source resume text and job descriptions are never logged or displayed.
- Cap request input and response size; do not automatically retry billable generation requests.

## Tasks

1. Test and implement bounded PDF/DOCX/TXT extraction.
2. Test and implement the redacted OpenAI-compatible adapter and JSON response parsing.
3. Test and implement result-schema validation, evidence checks and transparent ATS rubric.
4. Test and implement deterministic DOCX/PDF builders and round-trip text verification.
5. Add the Resume Maker page with consent, previews, progress, warnings and download buttons.
6. Create a non-personal fixture, generate both formats, render the DOCX to PNG/PDF, inspect every page and repair defects.
7. Update requirements and CURRENT documentation, then run all tests, compilation and dependency checks.

## Verification

- 50 repository tests passed, including extraction, transport, grounding, scoring, generated documents and page rendering.
- Python compilation and dependency integrity checks passed.
- A non-personal fixture produced round-trip-verified DOCX and PDF files; the LibreOffice-rendered DOCX and generated PDF were visually inspected with no clipping, overlap or missing glyphs.

## Deferred

- OCR for scanned/image-only PDFs.
- Direct job applications or transmission to employers.
- Persistent resume storage, accounts or shared history.
- Provider-specific Responses API features; Chat Completions is the compatibility baseline.

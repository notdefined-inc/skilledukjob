# Resume JD Alignment and PDF Preview Implementation Plan

> Status: Shipped on 1 July 2026. The implementation and checks below match current behavior.

**Goal:** Align generated resumes more closely with every material job-description requirement while preserving a clear boundary between supported candidate claims and unsupported gaps, eliminate false failures from inferred experience durations, and embed the generated PDF in the dashboard.

**Architecture:** Extend the model contract with an exhaustive `jd_requirements` evidence map. Supported requirements may be integrated into the resume only with exact source evidence; unsupported requirements remain visible in the dashboard and are never presented as candidate qualifications. Apply a deterministic pre-validation cleanup only to unsupported phrases such as “19 years of experience,” preserving the raw model JSON separately. Keep document generation single-column, text-only and ATS-oriented, and render the generated PDF with Streamlit's native PDF viewer.

**Tech stack:** Python 3.11, Streamlit 1.58, python-docx, ReportLab, pypdf, unittest.

## Truth contract

- Cover every material JD responsibility, hard skill, soft skill, title, education, experience-duration and location/work-authorisation requirement in the evidence map.
- Integrate supported JD terminology naturally into the title, summary, skills and evidence-backed bullets.
- Never add an unsupported requirement to the candidate's claimed skills, summary or work history.
- Show unsupported requirements beside the resume as gaps to verify or address.
- Remove only unsupported inferred `N years of experience` phrases before validation; retain the original model JSON for auditing.
- Do not promise a proprietary ATS score or fabricate measurable results to increase the local score.

## ATS content and format contract

- Require contact name plus any source-backed location/address, email, phone and web presence.
- Require summary, experience/work history and education headings where source content exists.
- Use the JD title as the target title when present.
- Preserve source dates and use consistent readable date ranges.
- Prefer five or more measurable results only when the source resume actually contains them.
- Avoid clichés, keyword stuffing and unsupported soft skills.
- Keep concise output under 1,000 words, using one font face per format, readable sizes, bold identity/role/company text, dark text, standard Letter pages, 1-inch margins, no tables/images/columns/headers/footers, and left-aligned content.
- Sanitize download filenames to ASCII-safe concise names.

## Tasks

1. Add tests and implement deterministic inferred-duration cleanup.
2. Add tests and extend the prompt/schema/validator with exhaustive JD requirement evidence mapping.
3. Add tests and implement deterministic ATS observations and gap display.
4. Add a native PDF preview for validated and unvalidated renderable outputs.
5. Update document typography/alignment only where required by the new format contract.
6. Render non-personal fixtures, inspect DOCX/PDF pages, sync CURRENT docs, and run the full verification suite.

## Verification

- 58 repository tests passed, including JD evidence mapping, inferred-duration cleanup, ATS observations, PDF preview state, document generation and existing sponsor/job behavior.
- Python compilation and dependency integrity checks passed.
- The revised non-personal DOCX and PDF each rendered as one clean page with left-aligned hierarchy, readable type, consistent margins, and no clipping, overlap or missing glyphs.

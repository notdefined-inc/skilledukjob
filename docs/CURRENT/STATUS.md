# Status

## Current work

- Sponsor-browser MVP is implemented against the 30 June 2026 Worker and Temporary Worker register.
- The dashboard includes a field guide for register columns, Worker and Temporary Worker licence types, A/B/provisional ratings, and visa routes.
- Organisation search provides cached, case-insensitive autocomplete with the top 10 exact, prefix, word-prefix, and substring matches.
- The dashboard provides an IT-sector evidence filter. Companies House SIC matches are labelled separately from low-confidence organisation-name keyword suggestions.
- A separate Jobs page searches Adzuna on explicit user action, retains advertised-versus-predicted salary provenance, and compares employer names with the sponsor register.
- Jobs-page inputs and filters persist across page navigation through durable Session State keys.
- The licensed-sponsor-only job filter accepts exact, legal-suffix and guarded similar-name matches; ambiguous matches remain excluded.
- A separate Resume Maker page extracts searchable PDF, DOCX and TXT resumes, sends them to a user-configured OpenAI-compatible provider only after explicit consent, and produces verified ATS-oriented DOCX and PDF files.
- Resume tailoring rejects unsupported contact details, employment metadata, qualifications, skills, source evidence and numeric claims. Missing job requirements remain visible instead of being fabricated.
- Resume generation supplies the model with an explicit source-resume numeric allowlist; rejected output identifies the unsupported tokens so failures are actionable without weakening the safeguard.
- Grounding failures retain and display the rejected JSON and an unvalidated preview in the current session. Schema-valid failures also provide explicitly named unvalidated DOCX/PDF drafts; malformed schemas remain non-renderable.
- New Resume Maker sessions default to the Z.AI Coding endpoint and `glm-5.1`; users can still replace both fields with another OpenAI-compatible provider.
- Resume generation uses a user-adjustable 30–300 second timeout with a 300-second default. Connect and slow-model read timeouts have separate safe error messages.
- Resume tailoring now maps every material JD requirement to supported exact resume evidence or an explicitly unsupported gap. Only supported terminology may become a candidate claim.
- Unsupported inferred experience-duration phrases are removed before validation and document generation, fixing false `19 years of experience` claims while retaining raw provider JSON.
- Validated and renderable unvalidated results include an embedded PDF preview, a JD evidence matrix, and deterministic ATS observations for contact, sections, title, dates, education, soft skills, seniority, measurable results, tone, web presence, word count and formatting.
- Generated DOCX output uses one Arial font family and left alignment; PDF uses one Helvetica family. Both remain text-only, single-column, Letter-sized, with 1-inch margins and no headers, footers, tables or images.
- The Resume Maker compares uploaded and suggested text side by side. Normalized evidence-backed JD phrases are highlighted green, unsupported requirements are red, and supported-but-omitted narrative requirements are amber.
- JD requirements carry explicit categories. Supported hard/soft skills omitted by the model are added deterministically with their exact evidence; unsupported terms never become candidate claims.
- Users can supply a target title when an advert omits one and can add verified achievement notes as additional grounding evidence. Model-inferred titles are labelled for review.
- ATS readiness is presented as a transparent local 100-point rubric with a 98-point target, not as an external ATS score or hiring guarantee.
- The OpenAI-compatible adapter uses the Requests transport after the standard-library urllib path was found to hang against Z.AI while Requests reached the same endpoint.
- Adzuna credentials are loaded only from environment variables or untracked Streamlit secrets; the credential shared in chat must be rotated before live use.
- Automated coverage includes schema validation, normalization, search, filters, sorting, pagination, case-insensitive organisation counts, safe website-search URLs, resume extraction, provider transport, grounding, scoring, document generation, and Streamlit page interactions.
- Full-register UI checks exercise initial rendering, organisation search, filtered counts, result contents, and page clamping through Streamlit's test runtime.

## Known limitations

- The source register contains no vacancies, occupations, industries, or verified company domains.
- The official June 2026 Companies House enrichment artifact is pending its 470 MB source download; until present, the dashboard explicitly uses keyword-only IT suggestions.
- Employer-name matches cannot determine whether an individual vacancy is eligible for sponsorship, and agency listings often remain unmatched.
- Scanned or image-only resume PDFs require OCR before upload.
- The Resume Maker uses the configured third-party provider's data handling terms; it does not persist resumes, but the provider receives the submitted text after consent.
- The local ATS-readiness rubric cannot reproduce proprietary employer or vendor scoring, and truthful source evidence can legitimately prevent the 98/100 target from being met.
- The model is asked to enumerate every material JD requirement, but users must still review the evidence matrix because no automated parser can guarantee perfect requirement extraction from every job advert.
- Additional achievement notes are trusted as user-verified evidence; users remain responsible for ensuring every supplied metric is accurate and defensible.
- Website actions open a web search and must not be interpreted as verified official links.
- Town/city and county values follow the source data and may contain inconsistent naming.
- A live localhost browser check was blocked by the workspace's socket-binding permission; the in-process Streamlit interaction tests do not require a network socket.
- The workspace is not currently a Git repository.

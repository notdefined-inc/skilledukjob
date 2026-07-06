# Resume Comparison and Evidence Flow Implementation Plan

> Status: Shipped on 1 July 2026. The implementation and checks below match current behavior.

**Goal:** Make JD tailoring auditable with side-by-side source/suggested resumes, accurate green/red requirement highlighting, explicit handling of missing job titles, and a safe path for users to add verified achievements.

**Architecture:** Extend each JD requirement with a category so supported hard/soft skills can be added deterministically to the generated skills list while responsibilities remain evidence-backed narrative content. Add a comparison module that escapes all text before highlighting supported JD phrases in green and renders unsupported requirements separately in red. Accept an optional user-selected target title and verified achievement notes as trusted user input, while retaining the original uploaded resume for comparison.

**Tech stack:** Python 3.11, Streamlit, standard library HTML/regex, pandas, unittest.

## Truth and UX contract

- Never add an unsupported JD keyword to summary, skills, experience or projects as though the candidate possesses it.
- Automatically retain/add supported JD hard and soft skills when exact resume or user-verified evidence exists.
- Show every unsupported JD requirement in red beside the comparison.
- Highlight supported requirement phrases in green in both source and suggested text where they actually occur.
- Do not mark case/punctuation variants such as `JavaScript`, `Javascript`, `React.js`, `HTML5` or `CSS3` as missing when normalized matching succeeds.
- Let the user enter a target job title when the advert omits one; otherwise label the model title as inferred.
- Let the user add verified achievements/metrics before generation. Treat them as source evidence, never invent enough metrics to reach a target count.
- Keep raw model JSON, ATS observations, PDF preview and validated/unvalidated downloads.

## Tasks

1. Test and add requirement categories plus deterministic supported-skill completion.
2. Test and add safe normalized comparison/highlighting utilities.
3. Add target-title and verified-achievement inputs to the provider request flow.
4. Add side-by-side source/suggested comparison, green supported terms and red gaps.
5. Update prompt guidance for end-to-end delivery, UX/design evidence and measurable outcomes.
6. Sync CURRENT documentation and run full verification.

## Verification

- 61 repository tests passed, including categorized JD evidence, automatic supported-skill completion, punctuation-tolerant matching, HTML escaping, title/achievement inputs, comparison UI, document generation and existing sponsor/job behavior.
- Python compilation and dependency integrity checks passed.
- No document-layout code changed in this iteration; the immediately preceding left-aligned DOCX/PDF render inspection remains current.

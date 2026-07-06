# UK Sponsor Browser

A small local Streamlit interface for searching and filtering the UK Worker and Temporary Worker sponsor register.

The register identifies licensed sponsors. It does not identify current vacancies, confirm that an organisation will sponsor a particular role, or provide verified company websites.

## Run locally

Python 3.11 or newer is recommended.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
streamlit run app.py
```

Open <http://localhost:8501> if Streamlit does not open it automatically.

By default, the app loads:

`SP_-_Worker_and_Temporary_Worker_Web_Register_-_2026-06-30.csv`

To use a differently named or updated register:

```bash
SPONSOR_CSV=/path/to/register.csv streamlit run app.py
```

The CSV must contain these columns:

- `Organisation Name`
- `Town/City`
- `County`
- `Type & Rating`
- `Route`

## Test

```bash
python -m unittest discover -s tests -v
```

## Current features

- Google-style organisation autocomplete with ranked top matches
- Route, sponsor type/rating, town/city, and county filters
- Stable sorting and pagination
- Matching record and organisation totals
- Filtered CSV download
- Per-record web search links for finding a company's official site
- In-dashboard explanations of every source field and sponsor licence ratings
- Evidence-labelled IT/technology classifications and filters

Website links intentionally open a search query because the government register does not supply verified domains.

Organisation suggestions start after two characters. Exact matches rank first,
followed by names that begin with the query, word-prefix matches, and substring
matches. Location searching remains available through the town/city and county
filters.

## IT sector evidence

The dashboard keeps sector enrichment separate from the government sponsor
fields:

- `IT & Technology (Companies House SIC)` uses a matched company's official SIC codes.
- `Possible IT (name keyword)` is a low-confidence suggestion from the organisation name.
- `Not identified as IT` means no configured IT SIC code was found for the matched company.
- `Not matched to Companies House` means no unambiguous company match was available.

Sector evidence describes an organisation, not its vacancies. Always verify the
company match and current job description.

To regenerate the derived enrichment after downloading the official Companies
House monthly snapshot:

```bash
python scripts/build_sector_enrichment.py \
  --sponsors SP_-_Worker_and_Temporary_Worker_Web_Register_-_2026-06-30.csv \
  --companies-house-zip /path/to/BasicCompanyDataAsOneFile-2026-06-01.zip \
  --snapshot-date 2026-06-01 \
  --output data/sponsor_company_sectors.csv
```

Set `SPONSOR_SECTOR_ENRICHMENT` to use a differently located derived CSV.

## Current job listings

The **Jobs** page searches the UK Adzuna API only when you press **Search current
jobs**. It supports job keywords, location, recency, minimum salary, contract type,
advertised-versus-predicted salary filtering, and conservative employer-name
matching against the sponsor register.

Job-search inputs and local result filters are copied into durable Session State
keys, so switching between the Sponsors and Jobs pages does not reset them.
Sponsor matching uses exact names first, then legal-suffix matching, then a guarded
multi-token similarity comparison. The sponsor-only filter includes `High`, `Medium`
and `Similar` matches, while excluding ambiguous candidates.

Copy the secrets example and add a newly rotated Adzuna credential locally:

```bash
cp .streamlit/secrets.toml.example .streamlit/secrets.toml
```

`secrets.toml` is ignored by Git. Alternatively, set `ADZUNA_APP_ID` and
`ADZUNA_APP_KEY` in the runtime environment. For Streamlit Community Cloud, add
the same `[adzuna]` section through the app's Secrets settings.

Never commit, log, or paste production API keys into chat. A key shared outside
the secret store should be rotated before use.

Adzuna is the source of vacancy and salary data. A High or Medium sponsor-name
match does not establish that a particular vacancy is eligible for sponsorship.

## Resume Maker

The **Resume Maker** page accepts PDF, DOCX and TXT resumes up to 5 MB, then
tailors the content to a pasted job description through an OpenAI-compatible
Chat Completions provider. PDF uploads must contain searchable text; OCR for
scanned documents is not included.

The page defaults to `https://api.z.ai/api/coding/paas/v4` and `glm-5.1`; replace
them to use another OpenAI-compatible provider. Enter the API key in the page.
The resume and job description leave the app only when
you acknowledge the provider notice and press **Generate tailored resume**.
Credentials, extracted text and generated files are held in the current
Streamlit session and are not written to application storage.

Generation waits up to 180 seconds by default. Increase the page's Generation
timeout control, up to 300 seconds, when a reasoning model needs longer.

The generated resume is available as a single-column DOCX and PDF. Every
rewritten skill and experience statement must be grounded in exact source-resume
evidence, and unsupported job requirements are reported separately. The
displayed score is a transparent local readiness rubric with a 98/100 target; it
is not a score from, or a guarantee about, any employer's ATS. Review every
statement before applying.

The provider response maps every material JD requirement to `Supported` with an
exact resume excerpt or `Unsupported` with no claimed evidence. Supported JD
language is used naturally in the target title, summary, skills and bullets;
unsupported requirements are highlighted in the dashboard rather than presented
as candidate qualifications. The ATS review covers contact details, summary,
headings, title/date/education alignment, soft skills, job level, measurable
results, tone, web presence, word count, fonts, layout and page setup.

The dashboard embeds the generated PDF for visual review before download.
Unsupported inferred phrases such as “19 years of experience” are removed
deterministically when the source resume does not state that duration, while the
raw provider JSON remains available for auditing.

The comparison view places the uploaded and suggested resumes side by side.
Evidence-backed JD phrases are highlighted in green, unsupported requirements
are shown as red chips, and supported requirements omitted from narrative text
are called out separately. Matching ignores harmless case and punctuation
differences such as `JavaScript`/`Javascript` and `React.js`/`React JS`.

If an advert omits its title, enter a target title in the optional field; otherwise
the model's inferred title is explicitly flagged for review. The optional verified
achievements field lets you provide missing factual metrics before generation.
Those notes become grounding evidence, so only enter facts you can substantiate.

If schema-valid model output fails grounding, the page shows an unvalidated
preview and raw JSON and provides clearly named unvalidated DOCX/PDF drafts.
These drafts may contain fabricated claims and require line-by-line review.
Malformed output that cannot be safely rendered remains JSON-only.

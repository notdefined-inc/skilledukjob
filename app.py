import os
from pathlib import Path

import streamlit as st
from streamlit_searchbox import st_searchbox

from sector_enrichment import (
    IT_SIC_CLASSIFICATION,
    NOT_IT_CLASSIFICATION,
    POSSIBLE_IT_CLASSIFICATION,
    UNMATCHED_CLASSIFICATION,
    SectorEnrichmentError,
    attach_sector_enrichment,
    build_sector_enrichment,
    load_sector_enrichment,
)
from sponsor_data import (
    REQUIRED_COLUMNS,
    SponsorDataError,
    apply_filters,
    build_organisation_index,
    build_website_search_url,
    count_unique_organisations,
    load_sponsors,
    paginate,
    suggest_organisations,
)


DEFAULT_CSV = "SP_-_Worker_and_Temporary_Worker_Web_Register_-_2026-06-30.csv"
DEFAULT_SECTOR_ENRICHMENT = "data/sponsor_company_sectors.csv"


st.set_page_config(
    page_title="UK Sponsor Browser",
    page_icon="🔎",
    layout="wide",
)


@st.cache_data(show_spinner="Loading sponsor register…")
def cached_sponsors(path, modified_time):
    del modified_time
    return load_sponsors(path)


@st.cache_data(show_spinner=False)
def cached_organisation_index(path, modified_time):
    return build_organisation_index(cached_sponsors(path, modified_time))


@st.cache_data(show_spinner="Loading sector evidence…")
def cached_sector_enrichment(path, modified_time):
    del modified_time
    return load_sector_enrichment(path)


@st.cache_data(show_spinner=False)
def cached_keyword_enrichment(sponsor_path, modified_time):
    return build_sector_enrichment(
        cached_sponsors(sponsor_path, modified_time),
        {},
        snapshot_date="",
    )


def options_for(frame, column):
    return sorted(
        (value for value in frame[column].unique().tolist() if value),
        key=str.casefold,
    )


st.title("UK Sponsor Browser")
st.caption("Search and filter the UK Worker and Temporary Worker sponsor register.")
st.warning(
    "This is a licensed sponsor register, not a vacancy list. A listing does not "
    "confirm open roles or sponsorship for a particular applicant."
)

with st.expander("What do these fields mean?"):
    st.markdown(
        """
- **Organisation Name** — the legal or trading name shown on the sponsor register.
- **Town/City and County** — the sponsor location recorded in the register. This may
  not be the location of a particular job.
- **Type & Rating** — **Worker** covers skilled or longer-term employment routes;
  **Temporary Worker** covers specified temporary routes. An **A rating** is a full
  sponsor licence. A **B rating** means the licence has been downgraded and the
  sponsor generally cannot assign certificates to new workers until it completes an
  improvement plan. **Provisional** is a restricted UK Expansion Worker rating.
- **Route** — the immigration route the organisation is licensed to sponsor, such as
  **Skilled Worker**. It does not show whether the organisation has a vacancy.

For most skilled job searches, start with **Worker (A rating)** and the
**Skilled Worker** route. This narrows the register but does not guarantee that a
company is recruiting or will sponsor a particular role.

[Read the official GOV.UK licence-rating guidance](https://www.gov.uk/uk-visa-sponsorship-employers/your-licence-rating)
"""
    )

csv_path = Path(os.environ.get("SPONSOR_CSV", DEFAULT_CSV)).expanduser()
sector_path = Path(
    os.environ.get("SPONSOR_SECTOR_ENRICHMENT", DEFAULT_SECTOR_ENRICHMENT)
).expanduser()

try:
    modified_time = csv_path.stat().st_mtime_ns
    sponsors = cached_sponsors(str(csv_path), modified_time)
    organisation_index = cached_organisation_index(str(csv_path), modified_time)
    if sector_path.is_file():
        sector_enrichment = cached_sector_enrichment(
            str(sector_path), sector_path.stat().st_mtime_ns
        )
        has_companies_house_data = True
    else:
        sector_enrichment = cached_keyword_enrichment(str(csv_path), modified_time)
        has_companies_house_data = False
    sponsors = attach_sector_enrichment(sponsors, sector_enrichment)
except (OSError, SponsorDataError, SectorEnrichmentError) as error:
    st.error(str(error))
    st.info(
        "Place the government CSV beside app.py or set SPONSOR_CSV to its path."
    )
    st.stop()

if not has_companies_house_data:
    st.info(
        "Companies House enrichment is not available yet. IT suggestions currently "
        "use organisation-name keywords only."
    )

with st.sidebar:
    st.header("Filters")
    routes = st.multiselect("Visa route", options_for(sponsors, "Route"))
    ratings = st.multiselect(
        "Sponsor type and rating", options_for(sponsors, "Type & Rating")
    )
    towns = st.multiselect("Town or city", options_for(sponsors, "Town/City"))
    counties = st.multiselect("County", options_for(sponsors, "County"))
    it_evidence = st.multiselect(
        "IT sector evidence",
        (
            IT_SIC_CLASSIFICATION,
            POSSIBLE_IT_CLASSIFICATION,
            NOT_IT_CLASSIFICATION,
            UNMATCHED_CLASSIFICATION,
        ),
        help=(
            "Companies House SIC is stronger sector evidence. Name-keyword matches "
            "are suggestions and need manual checking."
        ),
    )

search = st_searchbox(
    lambda term: suggest_organisations(organisation_index, term, limit=10),
    label="Search organisation",
    placeholder="Start typing a company name…",
    default_use_searchterm=True,
    edit_after_submit="option",
    debounce=200,
    key="organisation_search",
    help="Suggestions appear after two characters. Select one or keep typing to filter.",
)
search = search or ""

sort_col, order_col, size_col = st.columns([2, 1, 1])
with sort_col:
    sort_by = st.selectbox("Sort by", REQUIRED_COLUMNS, index=0)
with order_col:
    sort_order = st.selectbox("Order", ("A to Z", "Z to A"), index=0)
with size_col:
    page_size = st.selectbox("Rows per page", (25, 50, 100, 250), index=1)

filtered = apply_filters(
    sponsors,
    search=search,
    routes=routes,
    ratings=ratings,
    towns=towns,
    counties=counties,
    sort_by=sort_by,
    ascending=sort_order == "A to Z",
)
if it_evidence:
    filtered = filtered.loc[
        filtered["IT Classification"].isin(it_evidence)
    ].reset_index(drop=True)

total_records, filtered_records, unique_sponsors, it_organisations = st.columns(4)
total_records.metric("Register records", f"{len(sponsors):,}")
filtered_records.metric("Matching records", f"{len(filtered):,}")
unique_sponsors.metric(
    "Matching organisations", f"{count_unique_organisations(filtered):,}"
)
it_matches = filtered.loc[
    filtered["IT Classification"].isin(
        (IT_SIC_CLASSIFICATION, POSSIBLE_IT_CLASSIFICATION)
    )
]
it_organisations.metric(
    "IT-related organisations", f"{count_unique_organisations(it_matches):,}"
)

total_pages = max(1, (len(filtered) + page_size - 1) // page_size)
page = st.number_input(
    "Page",
    min_value=1,
    max_value=total_pages,
    value=1,
    step=1,
    help=f"{total_pages:,} page(s) for the current filters",
)
page_frame, current_page, total_pages = paginate(
    filtered, page=page, page_size=page_size
)

display_columns = [
    *REQUIRED_COLUMNS,
    "IT Classification",
    "Sector Source",
    "Match Confidence",
    "SIC Codes",
    "Company Number",
    "Companies House URI",
]
display_frame = page_frame.loc[:, display_columns].copy()
display_frame["Website search"] = [
    build_website_search_url(organisation, town)
    for organisation, town in zip(
        display_frame["Organisation Name"], display_frame["Town/City"]
    )
]

if display_frame.empty:
    st.info("No sponsor records match these filters.")
else:
    start = (current_page - 1) * page_size + 1
    end = start + len(display_frame) - 1
    st.caption(
        f"Showing {start:,}–{end:,} of {len(filtered):,} matching records "
        f"(page {current_page:,} of {total_pages:,})."
    )
    st.dataframe(
        display_frame,
        hide_index=True,
        width="stretch",
        height=620,
        column_config={
            "Organisation Name": st.column_config.TextColumn(width="large"),
            "Website search": st.column_config.LinkColumn(
                "Find website",
                display_text="Search",
                help="Search the web; the official domain is not supplied by the register.",
            ),
            "Companies House URI": st.column_config.LinkColumn(
                "Company record",
                display_text="View",
                help="Matched Companies House record; verify medium-confidence matches.",
            ),
        },
    )

st.download_button(
    "Download filtered CSV",
    data=filtered.to_csv(index=False).encode("utf-8"),
    file_name="uk-sponsor-register-filtered.csv",
    mime="text/csv",
    disabled=filtered.empty,
)

with st.expander("About this data"):
    st.write(
        "Each row is a sponsor-route record. The same organisation may appear more "
        "than once for different routes or sponsor types. Website links are search "
        "queries because the source CSV does not provide verified company domains."
    )

with st.expander("How IT classification works"):
    st.markdown(
        """
- **IT & Technology (Companies House SIC)** means a matched company has at least one
  configured technology-related SIC code. It is sector evidence, not proof of an IT vacancy.
- **Possible IT (name keyword)** is a low-confidence suggestion based only on words such
  as software, technology, digital, cyber, cloud, data, computer, or telecom.
- **Not identified as IT** means the matched company has no configured IT SIC code.
- **Not matched to Companies House** commonly includes public bodies, universities,
  charities, overseas entities, and trading names. It does not mean the organisation is
  outside IT.

Always verify the company record and its current vacancies before applying.
"""
    )

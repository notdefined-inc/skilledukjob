import os
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import streamlit as st
from streamlit.errors import StreamlitSecretNotFoundError

from adzuna_jobs import (
    AdzunaAPIError,
    AdzunaClient,
    AdzunaCredentials,
    build_sponsor_match_index,
    filter_jobs,
    match_jobs_to_sponsors,
)
from sponsor_data import load_sponsors


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CSV = PROJECT_ROOT / "SP_-_Worker_and_Temporary_Worker_Web_Register_-_2026-06-30.csv"


st.set_page_config(page_title="UK Technology Jobs", page_icon="💼", layout="wide")


@st.cache_data(show_spinner="Loading sponsor names…")
def cached_sponsors(path, modified_time):
    del modified_time
    return load_sponsors(path)


@st.cache_data(show_spinner=False)
def cached_sponsor_index(path, modified_time):
    return build_sponsor_match_index(cached_sponsors(path, modified_time))


def configured_credentials():
    app_id = os.environ.get("ADZUNA_APP_ID", "").strip()
    app_key = os.environ.get("ADZUNA_APP_KEY", "").strip()
    if not app_id or not app_key:
        try:
            section = st.secrets["adzuna"]
            app_id = app_id or str(section["app_id"]).strip()
            app_key = app_key or str(section["app_key"]).strip()
        except (KeyError, TypeError, StreamlitSecretNotFoundError):
            return None
    if not app_id or not app_key:
        return None
    return AdzunaCredentials(app_id, app_key)


def restore_widget(name, default):
    durable_key = f"jobs_{name}"
    widget_key = f"_jobs_{name}"
    if durable_key not in st.session_state:
        st.session_state[durable_key] = default
    st.session_state[widget_key] = st.session_state[durable_key]
    return widget_key


def store_widget(name):
    st.session_state[f"jobs_{name}"] = st.session_state[f"_jobs_{name}"]


def salary_display(job):
    minimum = job.get("salary_min")
    maximum = job.get("salary_max")
    if minimum is None and maximum is None:
        return "Not provided"
    if minimum is not None and maximum is not None:
        return f"£{minimum:,.0f}–£{maximum:,.0f}"
    value = minimum if minimum is not None else maximum
    prefix = "From" if minimum is not None else "Up to"
    return f"{prefix} £{value:,.0f}"


def jobs_table(jobs):
    rows = []
    for job in jobs:
        rows.append(
            {
                "Job": job["title"],
                "Employer": job["employer"],
                "Location": job["location"],
                "Salary": salary_display(job),
                "Salary source": (
                    "Adzuna estimate" if job["salary_predicted"] else "Advertised"
                ),
                "Posted": job["created"][:10],
                "Contract": " ".join(
                    value.replace("_", " ").title()
                    for value in (job["contract_time"], job["contract_type"])
                    if value
                ),
                "Licensed sponsor": job["sponsor_organisation"],
                "Sponsor match": job["sponsor_match_confidence"],
                "Apply": job["redirect_url"],
            }
        )
    return pd.DataFrame(rows)


st.title("UK Technology Jobs")
st.caption("Search current UK vacancies and compare employer names with the sponsor register.")
st.warning(
    "A sponsor-name match does not prove that a vacancy is eligible for sponsorship. "
    "Confirm the occupation code, salary rules and sponsorship with the employer."
)
st.markdown("Source: [Jobs by Adzuna](https://www.adzuna.co.uk/)")

credentials = configured_credentials()
if credentials is None:
    st.warning("Adzuna credentials are not configured.")
    st.write("Add rotated credentials locally without committing them:")
    st.code(
        '[adzuna]\napp_id = "replace-with-app-id"\napp_key = "replace-with-app-key"',
        language="toml",
    )
    st.caption("Save this as .streamlit/secrets.toml, then restart Streamlit.")
    st.stop()

csv_path = Path(os.environ.get("SPONSOR_CSV", str(DEFAULT_CSV))).expanduser()
try:
    modified_time = csv_path.stat().st_mtime_ns
    sponsor_index = cached_sponsor_index(str(csv_path), modified_time)
except (OSError, ValueError) as error:
    st.error(str(error))
    st.stop()

keywords = st.text_input(
    "Job keywords",
    key=restore_widget("keywords", "software engineer"),
    on_change=store_widget,
    args=("keywords",),
)
location = st.text_input(
    "Location",
    placeholder="London, Manchester, Remote…",
    key=restore_widget("location", ""),
    on_change=store_widget,
    args=("location",),
)
salary_col, age_col, results_col, contract_col = st.columns(4)
with salary_col:
    minimum_salary = st.number_input(
        "Minimum salary",
        min_value=0,
        max_value=500_000,
        step=5_000,
        key=restore_widget("minimum_salary", 0),
        on_change=store_widget,
        args=("minimum_salary",),
    )
with age_col:
    max_days_old = st.selectbox(
        "Posted within",
        (1, 3, 7, 14, 30),
        key=restore_widget("max_days_old", 14),
        on_change=store_widget,
        args=("max_days_old",),
    )
with results_col:
    results_per_page = st.selectbox(
        "Results",
        (10, 20, 30, 50),
        key=restore_widget("results_per_page", 20),
        on_change=store_widget,
        args=("results_per_page",),
    )
with contract_col:
    contract = st.selectbox(
        "Contract",
        ("Any", "Full time", "Permanent", "Full-time permanent"),
        key=restore_widget("contract", "Any"),
        on_change=store_widget,
        args=("contract",),
    )
search_clicked = st.button("Search current jobs", type="primary")

if search_clicked:
    client = AdzunaClient(credentials)
    try:
        with st.spinner("Searching Adzuna…"):
            response = client.search_jobs(
                keywords=keywords,
                location=location,
                results_per_page=results_per_page,
                minimum_salary=minimum_salary,
                max_days_old=max_days_old,
                full_time=contract in {"Full time", "Full-time permanent"},
                permanent=contract in {"Permanent", "Full-time permanent"},
            )
        st.session_state["adzuna_jobs"] = match_jobs_to_sponsors(
            response.jobs, sponsor_index
        )
        st.session_state["adzuna_total_count"] = response.total_count
        st.session_state["adzuna_fetched_at"] = datetime.now(timezone.utc).isoformat()
    except AdzunaAPIError as error:
        st.error(str(error))

jobs = st.session_state.get("adzuna_jobs", [])
if not jobs:
    st.info("Choose keywords and location, then search for current jobs.")
    st.stop()

st.subheader("Results")
filter_salary, filter_max, filter_disclosed, filter_sponsor = st.columns(4)
with filter_salary:
    local_minimum = st.number_input(
        "Filter minimum salary",
        min_value=0,
        max_value=500_000,
        step=5_000,
        key=restore_widget("filter_minimum_salary", 0),
        on_change=store_widget,
        args=("filter_minimum_salary",),
    )
with filter_max:
    local_maximum = st.number_input(
        "Filter maximum salary",
        min_value=0,
        max_value=500_000,
        step=5_000,
        key=restore_widget("filter_maximum_salary", 0),
        on_change=store_widget,
        args=("filter_maximum_salary",),
    )
with filter_disclosed:
    disclosed_only = st.checkbox(
        "Advertised salary only",
        key=restore_widget("disclosed_only", False),
        on_change=store_widget,
        args=("disclosed_only",),
    )
with filter_sponsor:
    sponsor_only = st.checkbox(
        "Licensed sponsor matches only",
        key=restore_widget("sponsor_only", False),
        on_change=store_widget,
        args=("sponsor_only",),
    )

try:
    visible_jobs = filter_jobs(
        jobs,
        minimum_salary=local_minimum,
        maximum_salary=local_maximum,
        disclosed_only=disclosed_only,
        sponsor_only=sponsor_only,
    )
except AdzunaAPIError as error:
    st.error(str(error))
    visible_jobs = []

total_col, fetched_col, shown_col = st.columns(3)
total_col.metric("Adzuna matches", f'{st.session_state.get("adzuna_total_count", 0):,}')
shown_col.metric("Shown", f"{len(visible_jobs):,}")
fetched = st.session_state.get("adzuna_fetched_at", "")
fetched_col.metric("Last fetched (UTC)", fetched[11:19] if fetched else "Unknown")

if visible_jobs:
    st.dataframe(
        jobs_table(visible_jobs),
        hide_index=True,
        width="stretch",
        column_config={
            "Job": st.column_config.TextColumn(width="large"),
            "Apply": st.column_config.LinkColumn(display_text="View job"),
        },
    )
else:
    st.info("No fetched jobs match the local filters.")

with st.expander("How job and sponsor matching works"):
    st.write(
        "High confidence requires an exact normalized employer name. Medium confidence "
        "allows only a unique legal-suffix difference such as Ltd versus Limited. Similar "
        "uses a guarded multi-token name comparison and is included by the licensed-sponsor "
        "filter; ambiguous candidates are excluded. Agency listings and trading names "
        "frequently remain unmatched. Salary values are labelled as advertised or predicted "
        "using Adzuna's source flag."
    )

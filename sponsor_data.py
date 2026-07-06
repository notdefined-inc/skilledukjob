from pathlib import Path
from urllib.parse import urlencode

import pandas as pd


REQUIRED_COLUMNS = (
    "Organisation Name",
    "Town/City",
    "County",
    "Type & Rating",
    "Route",
)
SEARCH_COLUMNS = ("Organisation Name", "Town/City", "County")


class SponsorDataError(ValueError):
    """Raised when sponsor data or filter input is invalid."""


def load_sponsors(path):
    csv_path = Path(path).expanduser()
    if not csv_path.is_file():
        raise SponsorDataError(f"Sponsor CSV was not found: {csv_path}")

    try:
        frame = pd.read_csv(
            csv_path,
            dtype=str,
            keep_default_na=False,
            encoding="utf-8-sig",
        )
    except (OSError, UnicodeError, pd.errors.ParserError) as error:
        raise SponsorDataError(f"Could not read sponsor CSV: {error}") from error

    missing = [column for column in REQUIRED_COLUMNS if column not in frame.columns]
    if missing:
        raise SponsorDataError(
            "Sponsor CSV is missing required columns: " + ", ".join(missing)
        )

    return _clean_text(frame.loc[:, REQUIRED_COLUMNS])


def apply_filters(
    frame,
    *,
    search="",
    routes=None,
    ratings=None,
    towns=None,
    counties=None,
    sort_by="Organisation Name",
    ascending=True,
):
    if sort_by not in REQUIRED_COLUMNS:
        raise SponsorDataError(f"Unknown sort column: {sort_by}")

    result = _clean_text(frame)
    query = str(search).strip()
    if query:
        matches = pd.Series(False, index=result.index)
        for column in SEARCH_COLUMNS:
            matches |= result[column].str.contains(query, case=False, regex=False, na=False)
        result = result.loc[matches]

    for column, selected in (
        ("Route", routes),
        ("Type & Rating", ratings),
        ("Town/City", towns),
        ("County", counties),
    ):
        values = _selected_values(selected)
        if values:
            result = result.loc[result[column].isin(values)]

    return result.sort_values(
        sort_by,
        ascending=bool(ascending),
        kind="stable",
        key=lambda series: series.str.casefold(),
    ).reset_index(drop=True)


def paginate(frame, *, page, page_size):
    try:
        requested_page = int(page)
        normalized_page_size = int(page_size)
    except (TypeError, ValueError) as error:
        raise SponsorDataError("Page and page size must be integers") from error

    if normalized_page_size < 1:
        raise SponsorDataError("Invalid page size: it must be at least 1")

    total_pages = max(1, (len(frame) + normalized_page_size - 1) // normalized_page_size)
    current_page = min(max(1, requested_page), total_pages)
    start = (current_page - 1) * normalized_page_size
    stop = start + normalized_page_size
    return frame.iloc[start:stop].copy(), current_page, total_pages


def build_website_search_url(organisation, town=""):
    name = str(organisation).strip()[:200]
    location = str(town).strip()[:100]
    if not name:
        raise SponsorDataError("Organisation name is required for website search")

    query = f'"{name}"'
    if location:
        query += f" {location}"
    query += " official website"
    return "https://www.google.com/search?" + urlencode({"q": query})


def count_unique_organisations(frame):
    if "Organisation Name" not in frame.columns:
        raise SponsorDataError("Organisation Name column is required")
    names = frame["Organisation Name"].fillna("").astype(str).str.strip()
    return names.loc[names.ne("")].str.casefold().nunique()


def build_organisation_index(frame):
    if "Organisation Name" not in frame.columns:
        raise SponsorDataError("Organisation Name column is required")

    unique = {}
    for raw_name in frame["Organisation Name"]:
        name = str(raw_name).strip()
        folded = name.casefold()
        if name and folded not in unique:
            unique[folded] = name
    return tuple(sorted(((name, folded) for folded, name in unique.items()), key=lambda item: item[1]))


def suggest_organisations(index, query, *, limit=10):
    try:
        normalized_limit = int(limit)
    except (TypeError, ValueError) as error:
        raise SponsorDataError("Suggestion limit must be an integer") from error
    if normalized_limit < 1:
        raise SponsorDataError("Suggestion limit must be at least 1")

    term = str(query).strip().casefold()
    if len(term) < 2:
        return []

    matches = []
    for name, folded in index:
        if folded == term:
            rank = 0
        elif folded.startswith(term):
            rank = 1
        elif any(word.startswith(term) for word in folded.split()):
            rank = 2
        elif term in folded:
            rank = 3
        else:
            continue
        matches.append((rank, len(name), folded, name))

    matches.sort()
    return [match[3] for match in matches[:normalized_limit]]


def _clean_text(frame):
    cleaned = frame.copy()
    for column in REQUIRED_COLUMNS:
        cleaned[column] = cleaned[column].fillna("").astype(str).str.strip()
    return cleaned


def _selected_values(values):
    if values is None:
        return []
    return [str(value).strip() for value in values if str(value).strip()]

import json
import math
import re
from dataclasses import dataclass
from difflib import SequenceMatcher
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from sector_enrichment import normalize_match_text


API_ROOT = "https://api.adzuna.com/v1/api/jobs/gb/search"
_LEGAL_SUFFIX = re.compile(r"\s+(?:limited|ltd|plc|llp|incorporated|inc)$")
_FUZZY_STOPWORDS = {
    "and",
    "company",
    "group",
    "holdings",
    "services",
    "solutions",
    "the",
    "uk",
}


class AdzunaAPIError(ValueError):
    """Raised for safe-to-display Adzuna configuration or request errors."""


@dataclass(frozen=True, repr=False)
class AdzunaCredentials:
    app_id: str
    app_key: str

    def __post_init__(self):
        if not str(self.app_id).strip() or not str(self.app_key).strip():
            raise AdzunaAPIError("Adzuna credentials are incomplete")

    def __repr__(self):
        return "AdzunaCredentials(app_id=<redacted>, app_key=<redacted>)"


@dataclass(frozen=True)
class JobSearchResult:
    jobs: list
    total_count: int


class AdzunaClient:
    def __init__(self, credentials, *, transport=None, timeout=10):
        self._credentials = credentials
        self._transport = transport or _request_json
        self._timeout = timeout

    def search_jobs(
        self,
        *,
        keywords,
        location="",
        page=1,
        results_per_page=20,
        minimum_salary=None,
        max_days_old=30,
        full_time=False,
        permanent=False,
    ):
        keywords = _bounded_text(keywords, "keywords", required=True, maximum=200)
        location = _bounded_text(location, "location", required=False, maximum=100)
        page = _bounded_integer(page, "page", minimum=1, maximum=1000)
        results_per_page = _bounded_integer(
            results_per_page,
            "results per page",
            minimum=1,
            maximum=50,
        )
        max_days_old = _bounded_integer(
            max_days_old,
            "maximum job age",
            minimum=1,
            maximum=90,
        )

        params = {
            "app_id": self._credentials.app_id,
            "app_key": self._credentials.app_key,
            "results_per_page": results_per_page,
            "what": keywords,
            "sort_by": "date",
            "max_days_old": max_days_old,
            "content-type": "application/json",
        }
        if location:
            params["where"] = location
        if minimum_salary not in (None, "", 0):
            params["salary_min"] = _bounded_number(
                minimum_salary, "minimum salary", minimum=0
            )
        if full_time:
            params["full_time"] = 1
        if permanent:
            params["permanent"] = 1

        url = f"{API_ROOT}/{page}?{urlencode(params)}"
        try:
            payload = self._transport(url, self._timeout)
        except AdzunaAPIError:
            raise
        except Exception as error:
            raise AdzunaAPIError("Adzuna request failed") from error

        if not isinstance(payload, dict) or not isinstance(payload.get("results"), list):
            raise AdzunaAPIError("Adzuna returned an unexpected response")
        jobs = [_parse_job(item) for item in payload["results"] if isinstance(item, dict)]
        try:
            total_count = int(payload.get("count", len(jobs)))
        except (TypeError, ValueError):
            total_count = len(jobs)
        return JobSearchResult(jobs=jobs, total_count=max(0, total_count))


def build_sponsor_match_index(sponsors):
    if "Organisation Name" not in sponsors.columns:
        raise AdzunaAPIError("Sponsor data is missing Organisation Name")
    exact = {}
    loose = {}
    token_index = {}
    for raw_name in sponsors["Organisation Name"]:
        name = str(raw_name).strip()
        if not name:
            continue
        exact.setdefault(normalize_match_text(name), set()).add(name)
        loose_name = _loose_company_name(name)
        loose.setdefault(loose_name, set()).add(name)
        for token in _meaningful_tokens(loose_name):
            token_index.setdefault(token, set()).add(loose_name)
    return {"exact": exact, "loose": loose, "tokens": token_index}


def match_jobs_to_sponsors(jobs, sponsor_index):
    matched_jobs = []
    for job in jobs:
        result = dict(job)
        employer = str(job.get("employer", "")).strip()
        exact = sponsor_index["exact"].get(normalize_match_text(employer), set())
        loose = sponsor_index["loose"].get(_loose_company_name(employer), set())
        if len(exact) == 1:
            confidence, sponsor = "High", next(iter(exact))
        elif len(exact) > 1:
            confidence, sponsor = "Ambiguous", ""
        elif len(loose) == 1:
            confidence, sponsor = "Medium", next(iter(loose))
        elif len(loose) > 1:
            confidence, sponsor = "Ambiguous", ""
        else:
            confidence, sponsor = _similar_sponsor_match(employer, sponsor_index)
        result["sponsor_organisation"] = sponsor
        result["sponsor_match_confidence"] = confidence
        matched_jobs.append(result)
    return matched_jobs


def filter_jobs(
    jobs,
    *,
    minimum_salary=None,
    maximum_salary=None,
    disclosed_only=False,
    sponsor_only=False,
):
    minimum = (
        None
        if minimum_salary in (None, "", 0)
        else _bounded_number(minimum_salary, "minimum salary", minimum=0)
    )
    maximum = (
        None
        if maximum_salary in (None, "", 0)
        else _bounded_number(maximum_salary, "maximum salary", minimum=0)
    )
    if minimum is not None and maximum is not None and minimum > maximum:
        raise AdzunaAPIError("Minimum salary cannot exceed maximum salary")

    result = []
    for job in jobs:
        salary_min = _optional_number(job.get("salary_min"))
        salary_max = _optional_number(job.get("salary_max"))
        if minimum is not None and (salary_max is None or salary_max < minimum):
            continue
        if maximum is not None and (salary_min is None or salary_min > maximum):
            continue
        if disclosed_only and (
            salary_min is None
            or salary_max is None
            or bool(job.get("salary_predicted"))
        ):
            continue
        if sponsor_only and job.get("sponsor_match_confidence") not in {
            "High",
            "Medium",
            "Similar",
        }:
            continue
        result.append(job)
    return result


def _request_json(url, timeout):
    request = Request(
        url,
        headers={"Accept": "application/json", "User-Agent": "UKSponsorBrowser/0.1"},
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            content = response.read(5_000_001)
    except HTTPError as error:
        raise AdzunaAPIError(f"Adzuna request failed with status {error.code}") from error
    except (OSError, URLError) as error:
        raise AdzunaAPIError("Could not connect to Adzuna") from error
    if len(content) > 5_000_000:
        raise AdzunaAPIError("Adzuna response was unexpectedly large")
    try:
        return json.loads(content.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError) as error:
        raise AdzunaAPIError("Adzuna returned invalid JSON") from error


def _parse_job(item):
    company = item.get("company") if isinstance(item.get("company"), dict) else {}
    location = item.get("location") if isinstance(item.get("location"), dict) else {}
    category = item.get("category") if isinstance(item.get("category"), dict) else {}
    return {
        "id": str(item.get("id", "")),
        "title": str(item.get("title", "")).strip(),
        "employer": str(company.get("display_name", "")).strip(),
        "location": str(location.get("display_name", "")).strip(),
        "created": str(item.get("created", "")).strip(),
        "description": str(item.get("description", "")).strip(),
        "redirect_url": str(item.get("redirect_url", "")).strip(),
        "category": str(category.get("label", "")).strip(),
        "contract_type": str(item.get("contract_type", "")).strip(),
        "contract_time": str(item.get("contract_time", "")).strip(),
        "salary_min": _optional_number(item.get("salary_min")),
        "salary_max": _optional_number(item.get("salary_max")),
        "salary_predicted": _as_boolean(item.get("salary_is_predicted")),
    }


def _loose_company_name(value):
    normalized = normalize_match_text(value)
    previous = None
    while normalized and normalized != previous:
        previous = normalized
        normalized = _LEGAL_SUFFIX.sub("", normalized).strip()
    return normalized


def _similar_sponsor_match(employer, sponsor_index):
    employer_name = _loose_company_name(employer)
    employer_tokens = _meaningful_tokens(employer_name)
    if len(employer_name) < 8 or len(employer_tokens) < 2:
        return "Unmatched", ""

    candidate_keys = set()
    for token in employer_tokens:
        candidate_keys.update(sponsor_index["tokens"].get(token, set()))
    if not candidate_keys:
        return "Unmatched", ""

    scored = []
    for candidate_key in candidate_keys:
        candidate_tokens = _meaningful_tokens(candidate_key)
        compatible = _compatible_token_count(employer_tokens, candidate_tokens)
        if compatible < 2:
            continue
        coverage = compatible / max(len(employer_tokens), len(candidate_tokens))
        sequence = SequenceMatcher(None, employer_name, candidate_key).ratio()
        score = (0.65 * sequence) + (0.35 * coverage)
        if score >= 0.84:
            scored.append((score, candidate_key))
    if not scored:
        return "Unmatched", ""

    scored.sort(reverse=True)
    best_score, best_key = scored[0]
    if len(scored) > 1 and best_score - scored[1][0] < 0.04:
        return "Ambiguous", ""
    sponsors = sponsor_index["loose"].get(best_key, set())
    if len(sponsors) != 1:
        return "Ambiguous", ""
    return "Similar", next(iter(sponsors))


def _meaningful_tokens(value):
    return tuple(
        token
        for token in normalize_match_text(value).split()
        if len(token) >= 3 and token not in _FUZZY_STOPWORDS
    )


def _compatible_token_count(left_tokens, right_tokens):
    matched_right = set()
    count = 0
    for left in left_tokens:
        for index, right in enumerate(right_tokens):
            if index in matched_right:
                continue
            prefix_match = min(len(left), len(right)) >= 4 and (
                left.startswith(right) or right.startswith(left)
            )
            if left == right or prefix_match:
                matched_right.add(index)
                count += 1
                break
    return count


def _bounded_text(value, label, *, required, maximum):
    text = str(value or "").strip()
    if required and not text:
        raise AdzunaAPIError(f"Job {label} are required")
    if len(text) > maximum:
        raise AdzunaAPIError(f"Job {label} are too long")
    return text


def _bounded_integer(value, label, *, minimum, maximum):
    try:
        number = int(value)
    except (TypeError, ValueError) as error:
        raise AdzunaAPIError(f"Invalid {label}") from error
    if number < minimum or number > maximum:
        raise AdzunaAPIError(f"Invalid {label}: expected {minimum} to {maximum}")
    return number


def _bounded_number(value, label, *, minimum):
    try:
        number = float(value)
    except (TypeError, ValueError) as error:
        raise AdzunaAPIError(f"Invalid {label}") from error
    if not math.isfinite(number) or number < minimum:
        raise AdzunaAPIError(f"Invalid {label}")
    return int(number) if number.is_integer() else number


def _optional_number(value):
    if value in (None, ""):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    return int(number) if number.is_integer() else number


def _as_boolean(value):
    if isinstance(value, str):
        return value.strip().casefold() in {"1", "true", "yes"}
    return bool(value)

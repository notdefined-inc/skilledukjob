import csv
import io
import re
import unicodedata
import zipfile
from collections import defaultdict
from pathlib import Path

import pandas as pd


IT_SIC_CODES = frozenset(
    {
        "26110",
        "26120",
        "26200",
        "26301",
        "26309",
        "26400",
        "26800",
        "46510",
        "46520",
        "47410",
        "47421",
        "47429",
        "58210",
        "58290",
        "61100",
        "61200",
        "61300",
        "61900",
        "62011",
        "62012",
        "62020",
        "62030",
        "62090",
        "63110",
        "63120",
        "95110",
        "95120",
    }
)

IT_SIC_CLASSIFICATION = "IT & Technology (Companies House SIC)"
POSSIBLE_IT_CLASSIFICATION = "Possible IT (name keyword)"
NOT_IT_CLASSIFICATION = "Not identified as IT"
UNMATCHED_CLASSIFICATION = "Not matched to Companies House"

ENRICHMENT_COLUMNS = (
    "Organisation Name",
    "Town/City",
    "IT Classification",
    "Sector Source",
    "Match Confidence",
    "Match Reason",
    "Company Name",
    "Company Number",
    "Registered Town",
    "SIC Codes",
    "Companies House URI",
    "Companies House Snapshot",
)

_TECH_KEYWORDS = re.compile(
    r"\b(?:software|technolog(?:y|ies)|tech|digital|cyber|cloud|data|computer|"
    r"computing|telecom(?:s|munications)?|informatics|networks?|systems?)\b",
    flags=re.IGNORECASE,
)
_SIC_CODE = re.compile(r"^\s*(\d{5})\b")
_COMPANY_FIELDS = {
    "CompanyName",
    "CompanyNumber",
    "RegAddress.PostTown",
    "SICCode.SicText_1",
}
_SIC_FIELDS = tuple(f"SICCode.SicText_{number}" for number in range(1, 5))


class SectorEnrichmentError(ValueError):
    """Raised when sector-enrichment inputs are invalid."""


def normalize_match_text(value):
    text = unicodedata.normalize("NFKC", str(value or "")).casefold()
    text = text.replace("&", " and ")
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return " ".join(text.split())


def extract_sic_codes(values):
    codes = []
    for value in values:
        match = _SIC_CODE.match(str(value or ""))
        if match and match.group(1) not in codes:
            codes.append(match.group(1))
    return tuple(codes)


def classify_it_sector(organisation_name, sic_codes, *, matched):
    if any(str(code) in IT_SIC_CODES for code in sic_codes):
        return IT_SIC_CLASSIFICATION, "Companies House SIC"
    if _TECH_KEYWORDS.search(str(organisation_name or "")):
        return POSSIBLE_IT_CLASSIFICATION, "Organisation name keyword"
    if matched:
        return NOT_IT_CLASSIFICATION, "Companies House SIC"
    return UNMATCHED_CLASSIFICATION, "No sector evidence"


def resolve_company_candidate(sponsor_town, candidates):
    if not candidates:
        return None, "Unmatched", "No exact normalized company-name match"

    normalized_town = normalize_match_text(sponsor_town)
    town_matches = [
        candidate
        for candidate in candidates
        if normalized_town
        and normalize_match_text(candidate.get("post_town", "")) == normalized_town
    ]
    if len(town_matches) == 1:
        return town_matches[0], "High", "Exact normalized name and town match"
    if len(candidates) == 1:
        return candidates[0], "Medium", "Unique exact normalized name match; town differs"
    return None, "Ambiguous", "Multiple exact normalized name matches; no unique town match"


def build_sector_enrichment(sponsors, candidates_by_name, *, snapshot_date):
    required = {"Organisation Name", "Town/City"}
    missing = sorted(required.difference(sponsors.columns))
    if missing:
        raise SectorEnrichmentError(
            "Sponsor data is missing required columns: " + ", ".join(missing)
        )

    unique_sponsors = sponsors.loc[:, ["Organisation Name", "Town/City"]].drop_duplicates()
    records = []
    for sponsor in unique_sponsors.itertuples(index=False, name=None):
        organisation, town = (str(value).strip() for value in sponsor)
        candidates = candidates_by_name.get(normalize_match_text(organisation), [])
        company, confidence, reason = resolve_company_candidate(town, candidates)
        sic_codes = company.get("sic_codes", ()) if company else ()
        classification, source = classify_it_sector(
            organisation,
            sic_codes,
            matched=company is not None,
        )
        records.append(
            {
                "Organisation Name": organisation,
                "Town/City": town,
                "IT Classification": classification,
                "Sector Source": source,
                "Match Confidence": confidence,
                "Match Reason": reason,
                "Company Name": company.get("company_name", "") if company else "",
                "Company Number": company.get("company_number", "") if company else "",
                "Registered Town": company.get("post_town", "") if company else "",
                "SIC Codes": "; ".join(sic_codes),
                "Companies House URI": company.get("uri", "") if company else "",
                "Companies House Snapshot": str(snapshot_date),
            }
        )
    return pd.DataFrame.from_records(records, columns=ENRICHMENT_COLUMNS)


def scan_companies_house_zip(path, sponsor_name_keys):
    zip_path = Path(path).expanduser()
    if not zip_path.is_file():
        raise SectorEnrichmentError(f"Companies House ZIP was not found: {zip_path}")

    wanted = {normalize_match_text(key) for key in sponsor_name_keys if key}
    candidates = defaultdict(list)
    seen_company_numbers = defaultdict(set)
    scanned = 0

    try:
        with zipfile.ZipFile(zip_path) as archive:
            members = [name for name in archive.namelist() if name.casefold().endswith(".csv")]
            if not members:
                raise SectorEnrichmentError("Companies House ZIP contains no CSV file")

            for member in members:
                with archive.open(member) as raw_file:
                    text_file = io.TextIOWrapper(raw_file, encoding="utf-8-sig", newline="")
                    reader = csv.DictReader(text_file)
                    missing = sorted(_COMPANY_FIELDS.difference(reader.fieldnames or ()))
                    if missing:
                        raise SectorEnrichmentError(
                            "Companies House CSV is missing fields: " + ", ".join(missing)
                        )

                    for row in reader:
                        scanned += 1
                        company_name = str(row.get("CompanyName", "")).strip()
                        name_key = normalize_match_text(company_name)
                        if name_key not in wanted:
                            continue
                        company_number = str(row.get("CompanyNumber", "")).strip()
                        if company_number in seen_company_numbers[name_key]:
                            continue
                        seen_company_numbers[name_key].add(company_number)
                        candidates[name_key].append(
                            {
                                "company_name": company_name,
                                "company_number": company_number,
                                "post_town": str(row.get("RegAddress.PostTown", "")).strip(),
                                "sic_codes": extract_sic_codes(
                                    row.get(field, "") for field in _SIC_FIELDS
                                ),
                                "uri": str(row.get("URI", "")).strip()
                                or (
                                    "http://data.companieshouse.gov.uk/doc/company/"
                                    + company_number
                                ),
                            }
                        )
    except (OSError, UnicodeError, csv.Error, zipfile.BadZipFile) as error:
        raise SectorEnrichmentError(
            f"Could not scan Companies House ZIP: {error}"
        ) from error

    return dict(candidates), scanned


def load_sector_enrichment(path):
    enrichment_path = Path(path).expanduser()
    if not enrichment_path.is_file():
        raise SectorEnrichmentError(
            f"Sector enrichment CSV was not found: {enrichment_path}"
        )
    try:
        enrichment = pd.read_csv(
            enrichment_path,
            dtype=str,
            keep_default_na=False,
            encoding="utf-8-sig",
        )
    except (OSError, UnicodeError, pd.errors.ParserError) as error:
        raise SectorEnrichmentError(
            f"Could not read sector enrichment CSV: {error}"
        ) from error

    missing = [column for column in ENRICHMENT_COLUMNS if column not in enrichment.columns]
    if missing:
        raise SectorEnrichmentError(
            "Sector enrichment CSV is missing columns: " + ", ".join(missing)
        )
    result = enrichment.loc[:, ENRICHMENT_COLUMNS].copy()
    for column in ENRICHMENT_COLUMNS:
        result[column] = result[column].fillna("").astype(str).str.strip()
    return result


def attach_sector_enrichment(sponsors, enrichment):
    key_columns = ["Organisation Name", "Town/City"]
    missing_sponsor = [column for column in key_columns if column not in sponsors.columns]
    missing_enrichment = [
        column for column in ENRICHMENT_COLUMNS if column not in enrichment.columns
    ]
    if missing_sponsor:
        raise SectorEnrichmentError(
            "Sponsor data is missing columns: " + ", ".join(missing_sponsor)
        )
    if missing_enrichment:
        raise SectorEnrichmentError(
            "Sector enrichment is missing columns: " + ", ".join(missing_enrichment)
        )
    if enrichment.duplicated(key_columns).any():
        raise SectorEnrichmentError(
            "Sector enrichment contains duplicate organisation/location keys"
        )

    extra_columns = [
        column for column in ENRICHMENT_COLUMNS if column not in key_columns
    ]
    result = sponsors.merge(
        enrichment.loc[:, [*key_columns, *extra_columns]],
        how="left",
        on=key_columns,
        sort=False,
        validate="many_to_one",
    )
    missing = result["IT Classification"].isna()
    if missing.any():
        fallback = result.loc[missing, "Organisation Name"].map(
            lambda name: classify_it_sector(name, (), matched=False)
        )
        result.loc[missing, "IT Classification"] = fallback.map(lambda value: value[0])
        result.loc[missing, "Sector Source"] = fallback.map(lambda value: value[1])
        result.loc[missing, "Match Confidence"] = "Unmatched"
        result.loc[missing, "Match Reason"] = "No enrichment row for sponsor location"

    for column in extra_columns:
        result[column] = result[column].fillna("")
    return result

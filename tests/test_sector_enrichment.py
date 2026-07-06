import tempfile
import unittest
import zipfile
from pathlib import Path

import pandas as pd

from sector_enrichment import (
    IT_SIC_CLASSIFICATION,
    POSSIBLE_IT_CLASSIFICATION,
    build_sector_enrichment,
    attach_sector_enrichment,
    classify_it_sector,
    extract_sic_codes,
    normalize_match_text,
    resolve_company_candidate,
    scan_companies_house_zip,
)


class SectorEnrichmentTests(unittest.TestCase):
    def test_match_normalization_handles_case_ampersands_and_punctuation(self):
        self.assertEqual(
            normalize_match_text("  A&B  Tech—Limited "),
            "a and b tech limited",
        )

    def test_extract_sic_codes_ignores_blank_and_malformed_values(self):
        self.assertEqual(
            extract_sic_codes(
                [
                    "62020 - Information technology consultancy activities",
                    "86101 - Hospital activities",
                    "None Supplied",
                    "",
                ]
            ),
            ("62020", "86101"),
        )

    def test_classification_prefers_sic_evidence_then_keyword_fallback(self):
        sic_result = classify_it_sector("Ordinary Name Ltd", ("62020",), matched=True)
        keyword_result = classify_it_sector("North Cloud Systems", (), matched=False)

        self.assertEqual(sic_result, (IT_SIC_CLASSIFICATION, "Companies House SIC"))
        self.assertEqual(
            keyword_result,
            (POSSIBLE_IT_CLASSIFICATION, "Organisation name keyword"),
        )

    def test_candidate_resolution_uses_town_and_rejects_ambiguity(self):
        leeds = {
            "company_name": "Example Limited",
            "company_number": "00000001",
            "post_town": "Leeds",
            "sic_codes": ("62020",),
            "uri": "http://data.companieshouse.gov.uk/doc/company/00000001",
        }
        london = {**leeds, "company_number": "00000002", "post_town": "London"}

        selected, confidence, reason = resolve_company_candidate("Leeds", [leeds, london])
        ambiguous, ambiguous_confidence, _ = resolve_company_candidate(
            "Manchester", [leeds, london]
        )
        single, single_confidence, _ = resolve_company_candidate("York", [leeds])

        self.assertEqual(selected["company_number"], "00000001")
        self.assertEqual(confidence, "High")
        self.assertIn("town", reason.lower())
        self.assertIsNone(ambiguous)
        self.assertEqual(ambiguous_confidence, "Ambiguous")
        self.assertEqual(single["company_number"], "00000001")
        self.assertEqual(single_confidence, "Medium")

    def test_build_enrichment_preserves_sponsor_locations_and_evidence(self):
        sponsors = pd.DataFrame(
            {
                "Organisation Name": ["Example Limited", "Example Limited", "Cloud Lab"],
                "Town/City": ["Leeds", "Leeds", "Bristol"],
            }
        )
        candidates = {
            normalize_match_text("Example Limited"): [
                {
                    "company_name": "EXAMPLE LIMITED",
                    "company_number": "00000001",
                    "post_town": "Leeds",
                    "sic_codes": ("62020",),
                    "uri": "http://data.companieshouse.gov.uk/doc/company/00000001",
                }
            ]
        }

        result = build_sector_enrichment(
            sponsors,
            candidates,
            snapshot_date="2026-06-01",
        )

        self.assertEqual(len(result), 2)
        example = result.loc[result["Organisation Name"] == "Example Limited"].iloc[0]
        cloud = result.loc[result["Organisation Name"] == "Cloud Lab"].iloc[0]
        self.assertEqual(example["IT Classification"], IT_SIC_CLASSIFICATION)
        self.assertEqual(example["Match Confidence"], "High")
        self.assertEqual(cloud["IT Classification"], POSSIBLE_IT_CLASSIFICATION)
        self.assertEqual(cloud["Match Confidence"], "Unmatched")

    def test_scan_zip_keeps_only_exact_normalized_sponsor_name_candidates(self):
        csv_text = "\n".join(
            [
                "CompanyName,CompanyNumber,RegAddress.PostTown,CompanyStatus,SICCode.SicText_1,SICCode.SicText_2,SICCode.SicText_3,SICCode.SicText_4,URI",
                'A&B Tech Limited,00000001,Leeds,Active,62020 - Information technology consultancy activities,,,,http://example.test/1',
                "Unrelated Limited,00000002,London,Active,86101 - Hospital activities,,,,http://example.test/2",
            ]
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "companies.zip"
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("companies.csv", csv_text)

            result, scanned = scan_companies_house_zip(
                path,
                {normalize_match_text("A and B Tech Limited")},
            )

        self.assertEqual(scanned, 2)
        candidates = result[normalize_match_text("A&B Tech Limited")]
        self.assertEqual(len(candidates), 1)
        self.assertEqual(candidates[0]["company_number"], "00000001")
        self.assertEqual(candidates[0]["sic_codes"], ("62020",))

    def test_attach_enrichment_keeps_every_sponsor_route_row(self):
        sponsors = pd.DataFrame(
            {
                "Organisation Name": ["Example Ltd", "Example Ltd"],
                "Town/City": ["Leeds", "Leeds"],
                "Route": ["Skilled Worker", "Creative Worker"],
            }
        )
        enrichment = pd.DataFrame(
            {
                "Organisation Name": ["Example Ltd"],
                "Town/City": ["Leeds"],
                "IT Classification": [IT_SIC_CLASSIFICATION],
                "Sector Source": ["Companies House SIC"],
                "Match Confidence": ["High"],
                "Match Reason": ["Exact normalized name and town match"],
                "Company Name": ["EXAMPLE LTD"],
                "Company Number": ["00000001"],
                "Registered Town": ["Leeds"],
                "SIC Codes": ["62020"],
                "Companies House URI": ["http://example.test/1"],
                "Companies House Snapshot": ["2026-06-01"],
            }
        )

        result = attach_sector_enrichment(sponsors, enrichment)

        self.assertEqual(len(result), 2)
        self.assertEqual(result["Route"].tolist(), ["Skilled Worker", "Creative Worker"])
        self.assertEqual(result["IT Classification"].nunique(), 1)


if __name__ == "__main__":
    unittest.main()

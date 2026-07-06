import tempfile
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pandas as pd

from sponsor_data import (
    SponsorDataError,
    apply_filters,
    build_organisation_index,
    build_website_search_url,
    count_unique_organisations,
    load_sponsors,
    paginate,
    suggest_organisations,
)


class SponsorDataTests(unittest.TestCase):
    def setUp(self):
        self.frame = pd.DataFrame(
            [
                {
                    "Organisation Name": " Alpha Tech Ltd ",
                    "Town/City": " London ",
                    "County": " Greater London ",
                    "Type & Rating": "Worker (A rating)",
                    "Route": "Skilled Worker",
                },
                {
                    "Organisation Name": "Beta Health",
                    "Town/City": "Leeds",
                    "County": "West Yorkshire",
                    "Type & Rating": "Worker (A rating)",
                    "Route": "Skilled Worker",
                },
                {
                    "Organisation Name": "Alpha Tech Ltd",
                    "Town/City": "London",
                    "County": "Greater London",
                    "Type & Rating": "Temporary Worker (A rating)",
                    "Route": "Creative Worker",
                },
            ]
        )

    def test_load_sponsors_trims_text_and_preserves_route_rows(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sponsors.csv"
            self.frame.to_csv(path, index=False)

            result = load_sponsors(path)

        self.assertEqual(len(result), 3)
        self.assertEqual(result.loc[0, "Organisation Name"], "Alpha Tech Ltd")
        self.assertEqual(result.loc[0, "Town/City"], "London")

    def test_load_sponsors_rejects_missing_required_columns(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "invalid.csv"
            self.frame.drop(columns=["Route"]).to_csv(path, index=False)

            with self.assertRaisesRegex(SponsorDataError, "Route"):
                load_sponsors(path)

    def test_search_matches_organisation_town_or_county_case_insensitively(self):
        london = apply_filters(self.frame, search="LONDON")
        yorkshire = apply_filters(self.frame, search="yorkshire")

        self.assertEqual(len(london), 2)
        self.assertEqual(yorkshire["Organisation Name"].tolist(), ["Beta Health"])

    def test_filters_accept_multiple_exact_values(self):
        result = apply_filters(
            self.frame,
            routes=["Skilled Worker", "Creative Worker"],
            ratings=["Temporary Worker (A rating)"],
            towns=["London"],
        )

        self.assertEqual(result["Route"].tolist(), ["Creative Worker"])

    def test_filters_preserve_enrichment_columns(self):
        enriched = self.frame.copy()
        enriched["IT Classification"] = ["IT", "Other", "IT"]

        result = apply_filters(enriched, search="Alpha")

        self.assertIn("IT Classification", result.columns)
        self.assertEqual(result["IT Classification"].tolist(), ["IT", "IT"])

    def test_sorting_is_stable_and_rejects_unknown_columns(self):
        result = apply_filters(
            self.frame,
            sort_by="Organisation Name",
            ascending=False,
        )

        self.assertEqual(result.iloc[0]["Organisation Name"], "Beta Health")
        with self.assertRaisesRegex(SponsorDataError, "sort"):
            apply_filters(self.frame, sort_by="Not a real column")

    def test_paginate_clamps_page_and_validates_page_size(self):
        page, current_page, total_pages = paginate(self.frame, page=99, page_size=2)

        self.assertEqual(current_page, 2)
        self.assertEqual(total_pages, 2)
        self.assertEqual(len(page), 1)
        with self.assertRaisesRegex(SponsorDataError, "page size"):
            paginate(self.frame, page=1, page_size=0)

    def test_website_link_is_a_search_query_not_a_guessed_domain(self):
        url = build_website_search_url("A&B Limited", "London")
        parsed = urlparse(url)
        query = parse_qs(parsed.query)["q"][0]

        self.assertEqual(parsed.netloc, "www.google.com")
        self.assertEqual(query, '"A&B Limited" London official website')
        self.assertNotIn("a&b-limited.com", url)

    def test_unique_organisation_count_is_case_insensitive(self):
        frame = pd.DataFrame(
            {
                "Organisation Name": ["Example Ltd", "EXAMPLE LTD", "Other Ltd"]
            }
        )

        self.assertEqual(count_unique_organisations(frame), 2)

    def test_organisation_index_removes_blank_and_case_duplicate_names(self):
        frame = pd.DataFrame(
            {
                "Organisation Name": [
                    "Example Ltd",
                    " EXAMPLE LTD ",
                    "",
                    "Other Ltd",
                ]
            }
        )

        self.assertEqual(
            build_organisation_index(frame),
            (("Example Ltd", "example ltd"), ("Other Ltd", "other ltd")),
        )

    def test_organisation_suggestions_rank_exact_prefix_word_then_substring(self):
        index = (
            ("Calphard Ltd", "calphard ltd"),
            ("Beta Alpha Ltd", "beta alpha ltd"),
            ("Alphabet Ltd", "alphabet ltd"),
            ("Alpha", "alpha"),
            ("Alpha Tech", "alpha tech"),
        )

        self.assertEqual(
            suggest_organisations(index, " ALPHA ", limit=5),
            ["Alpha", "Alpha Tech", "Alphabet Ltd", "Beta Alpha Ltd", "Calphard Ltd"],
        )
        self.assertEqual(suggest_organisations(index, "a"), [])


if __name__ == "__main__":
    unittest.main()

import unittest
from urllib.parse import parse_qs, urlparse

import pandas as pd

from adzuna_jobs import (
    AdzunaAPIError,
    AdzunaClient,
    AdzunaCredentials,
    build_sponsor_match_index,
    filter_jobs,
    match_jobs_to_sponsors,
)


class AdzunaJobsTests(unittest.TestCase):
    def setUp(self):
        self.payload = {
            "count": 2,
            "results": [
                {
                    "id": "job-1",
                    "title": "Software Engineer",
                    "company": {"display_name": "Example Technology Limited"},
                    "location": {"display_name": "London"},
                    "created": "2026-07-01T08:30:00Z",
                    "description": "Build reliable services.",
                    "redirect_url": "https://www.adzuna.co.uk/jobs/details/job-1",
                    "category": {"label": "IT Jobs", "tag": "it-jobs"},
                    "contract_type": "permanent",
                    "contract_time": "full_time",
                    "salary_min": 50000,
                    "salary_max": 65000,
                    "salary_is_predicted": 0,
                },
                {
                    "id": "job-2",
                    "title": "Cloud Engineer",
                    "company": {"display_name": "Agency Name"},
                    "location": {"display_name": "Manchester"},
                    "created": "2026-06-30T12:00:00Z",
                    "description": "Cloud platform role.",
                    "redirect_url": "https://www.adzuna.co.uk/jobs/details/job-2",
                    "salary_min": 70000,
                    "salary_max": 80000,
                    "salary_is_predicted": 1,
                },
            ],
        }

    def test_credentials_never_reveal_values_in_repr(self):
        credentials = AdzunaCredentials("test-app-id", "test-secret-key")

        rendered = repr(credentials)

        self.assertNotIn("test-app-id", rendered)
        self.assertNotIn("test-secret-key", rendered)
        self.assertIn("redacted", rendered.lower())

    def test_search_builds_valid_request_and_parses_jobs(self):
        captured = {}

        def transport(url, timeout):
            captured["url"] = url
            captured["timeout"] = timeout
            return self.payload

        client = AdzunaClient(
            AdzunaCredentials("test-app-id", "test-secret-key"),
            transport=transport,
        )

        result = client.search_jobs(
            keywords="software engineer",
            location="London",
            page=2,
            results_per_page=20,
            minimum_salary=40000,
            max_days_old=14,
        )

        parsed = urlparse(captured["url"])
        query = parse_qs(parsed.query)
        self.assertEqual(parsed.path, "/v1/api/jobs/gb/search/2")
        self.assertEqual(query["what"], ["software engineer"])
        self.assertEqual(query["where"], ["London"])
        self.assertEqual(query["salary_min"], ["40000"])
        self.assertEqual(query["max_days_old"], ["14"])
        self.assertEqual(result.total_count, 2)
        self.assertEqual(result.jobs[0]["employer"], "Example Technology Limited")
        self.assertEqual(result.jobs[0]["salary_predicted"], False)
        self.assertEqual(result.jobs[1]["salary_predicted"], True)

    def test_search_rejects_invalid_inputs_before_transport(self):
        def transport(url, timeout):
            self.fail("transport should not be called")

        client = AdzunaClient(
            AdzunaCredentials("test-app-id", "test-secret-key"),
            transport=transport,
        )

        with self.assertRaisesRegex(AdzunaAPIError, "keywords"):
            client.search_jobs(keywords="", location="")
        with self.assertRaisesRegex(AdzunaAPIError, "results"):
            client.search_jobs(keywords="python", location="", results_per_page=101)

    def test_filter_jobs_handles_salary_provenance_and_sponsor_only(self):
        jobs = [
            {
                "id": "1",
                "salary_min": 50000,
                "salary_max": 65000,
                "salary_predicted": False,
                "sponsor_match_confidence": "High",
            },
            {
                "id": "2",
                "salary_min": 70000,
                "salary_max": 80000,
                "salary_predicted": True,
                "sponsor_match_confidence": "Unmatched",
            },
            {
                "id": "3",
                "salary_min": None,
                "salary_max": None,
                "salary_predicted": False,
                "sponsor_match_confidence": "Medium",
            },
        ]

        result = filter_jobs(
            jobs,
            minimum_salary=60000,
            disclosed_only=True,
            sponsor_only=True,
        )

        self.assertEqual([job["id"] for job in result], ["1"])

    def test_job_employers_match_exact_then_unique_legal_suffix(self):
        sponsors = pd.DataFrame(
            {
                "Organisation Name": [
                    "Example Technology Limited",
                    "Another Systems Ltd",
                ]
            }
        )
        index = build_sponsor_match_index(sponsors)
        jobs = [
            {"employer": "Example Technology Limited"},
            {"employer": "Another Systems"},
            {"employer": "Unknown Employer"},
        ]

        result = match_jobs_to_sponsors(jobs, index)

        self.assertEqual(result[0]["sponsor_match_confidence"], "High")
        self.assertEqual(result[0]["sponsor_organisation"], "Example Technology Limited")
        self.assertEqual(result[1]["sponsor_match_confidence"], "Medium")
        self.assertEqual(result[1]["sponsor_organisation"], "Another Systems Ltd")
        self.assertEqual(result[2]["sponsor_match_confidence"], "Unmatched")

    def test_job_employer_uses_conservative_similar_name_match(self):
        sponsors = pd.DataFrame(
            {
                "Organisation Name": [
                    "Acme Technology Solutions Limited",
                    "Completely Different Care Ltd",
                ]
            }
        )
        index = build_sponsor_match_index(sponsors)
        jobs = [
            {"employer": "Acme Technology Solutions UK"},
            {"employer": "Acme Care Services UK"},
        ]

        result = match_jobs_to_sponsors(jobs, index)

        self.assertEqual(result[0]["sponsor_match_confidence"], "Similar")
        self.assertEqual(
            result[0]["sponsor_organisation"],
            "Acme Technology Solutions Limited",
        )
        self.assertEqual(result[1]["sponsor_match_confidence"], "Unmatched")

    def test_sponsor_only_filter_includes_similar_but_not_ambiguous(self):
        jobs = [
            {"id": "1", "sponsor_match_confidence": "Similar"},
            {"id": "2", "sponsor_match_confidence": "Ambiguous"},
        ]

        result = filter_jobs(jobs, sponsor_only=True)

        self.assertEqual([job["id"] for job in result], ["1"])


if __name__ == "__main__":
    unittest.main()

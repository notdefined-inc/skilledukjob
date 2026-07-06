import importlib
import importlib.util
import unittest

from tests.test_resume_model import JOB_DESCRIPTION, valid_tailored_resume


class ResumeATSAnalysisTests(unittest.TestCase):
    def test_analysis_covers_requested_ats_categories_and_requirement_gaps(self):
        self.assertIsNotNone(importlib.util.find_spec("resume_ats"))
        resume_ats = importlib.import_module("resume_ats")

        analysis = resume_ats.analyze_resume(valid_tailored_resume(), JOB_DESCRIPTION)

        categories = {check["category"] for check in analysis["checks"]}
        self.assertTrue(
            {
                "Contact Information",
                "Summary",
                "Section Headings",
                "Job Title Match",
                "Date Formatting",
                "Education Match",
                "File Type",
                "Soft Skills",
                "Job Level Match",
                "Measurable Results",
                "Resume Tone",
                "Web Presence",
                "Word Count",
                "Font Check",
                "Layout",
                "Page Setup",
            }.issubset(categories)
        )
        self.assertIn("Docker", analysis["unsupported_requirements"])
        self.assertIn("Python", analysis["supported_requirements"])
        self.assertLess(analysis["word_count"], 1_000)
        self.assertGreaterEqual(analysis["measurable_results"], 1)


if __name__ == "__main__":
    unittest.main()

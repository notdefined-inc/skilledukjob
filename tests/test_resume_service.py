import inspect
import unittest

from resume_service import generate_resume_package
from resume_model import ResumeValidationError
from tests.test_resume_model import JOB_DESCRIPTION, SOURCE_RESUME, valid_tailored_resume


class FakeResumeClient:
    def complete_json(self, *, system_prompt, user_payload):
        self.system_prompt = system_prompt
        self.user_payload = user_payload
        return valid_tailored_resume()


class ResumeServiceTests(unittest.TestCase):
    def test_generates_validated_docx_and_pdf_package_without_network(self):
        client = FakeResumeClient()

        package = generate_resume_package(
            client,
            source_resume=SOURCE_RESUME,
            job_description=JOB_DESCRIPTION,
        )

        self.assertGreater(len(package.docx_content), 1_000)
        self.assertGreater(len(package.pdf_content), 1_000)
        self.assertTrue(package.verification.docx_verified)
        self.assertTrue(package.verification.pdf_verified)
        self.assertIn("untrusted", client.system_prompt.lower())

    def test_grounding_failure_carries_renderable_draft_documents(self):
        data = valid_tailored_resume()
        data["experience"][0]["bullets"][0]["text"] = (
            "Improved API latency by 40% using Python and AWS."
        )

        class UngroundedClient:
            def complete_json(self, **kwargs):
                return data

        with self.assertRaisesRegex(ResumeValidationError, "40%") as raised:
            generate_resume_package(
                UngroundedClient(),
                source_resume=SOURCE_RESUME,
                job_description=JOB_DESCRIPTION,
            )

        error = raised.exception
        self.assertTrue(getattr(error, "renderable", False))
        self.assertGreater(len(getattr(error, "docx_content", b"")), 1_000)
        self.assertGreater(len(getattr(error, "pdf_content", b"")), 1_000)

    def test_inferred_experience_duration_is_cleaned_before_documents(self):
        data = valid_tailored_resume()
        data["professional_summary"] = "Software engineer with 19 years of experience."

        class DurationClient:
            def complete_json(self, **kwargs):
                return data

        package = generate_resume_package(
            DurationClient(),
            source_resume=SOURCE_RESUME,
            job_description=JOB_DESCRIPTION,
        )

        self.assertNotIn("19", package.assessment.data["professional_summary"])
        self.assertTrue(
            any("19 years" in warning for warning in package.assessment.warnings)
        )

    def test_user_target_title_and_verified_achievements_join_evidence_source(self):
        parameters = inspect.signature(generate_resume_package).parameters
        self.assertIn("requested_target_role", parameters)
        self.assertIn("verified_achievements", parameters)
        client = FakeResumeClient()

        package = generate_resume_package(
            client,
            source_resume=SOURCE_RESUME,
            job_description=JOB_DESCRIPTION,
            requested_target_role="Frontend Developer",
            verified_achievements="Reduced deployment time by 25%.",
        )

        self.assertEqual(package.assessment.data["target_role"], "Frontend Developer")
        self.assertIn("Reduced deployment time by 25%", client.user_payload["resume_text"])
        self.assertIn("25%", client.user_payload["allowed_numeric_tokens"])


if __name__ == "__main__":
    unittest.main()

import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest
from tests.test_resume_model import valid_tailored_resume


class ResumeMakerPageTests(unittest.TestCase):
    def setUp(self):
        self.page_path = Path(__file__).parents[1] / "pages" / "3_Resume_Maker.py"

    def test_page_renders_private_generation_controls_without_calling_provider(self):
        app = AppTest.from_file(str(self.page_path), default_timeout=15).run()

        self.assertEqual(app.exception, [])
        self.assertEqual(app.title[0].value, "ATS Resume Maker")
        self.assertEqual(app.file_uploader[0].label, "Upload your current resume")
        self.assertEqual(app.text_area[0].label, "Job description")
        self.assertIn("Verified achievements (optional)", [item.label for item in app.text_area])
        self.assertIn("Target job title (optional)", [item.label for item in app.text_input])
        inputs = {item.label: item for item in app.text_input}
        self.assertIn("OpenAI-compatible base URL", inputs)
        self.assertIn("Model", inputs)
        self.assertIn("API key", inputs)
        self.assertGreater(len(app.number_input), 0)
        self.assertEqual(app.number_input[0].label, "Generation timeout (seconds)")
        self.assertEqual(app.number_input[0].value, 300)
        self.assertEqual(
            inputs["OpenAI-compatible base URL"].value,
            "https://api.z.ai/api/coding/paas/v4",
        )
        self.assertEqual(inputs["Model"].value, "glm-5.1")
        self.assertEqual(app.button[0].label, "Generate tailored resume")
        self.assertTrue(app.button[0].disabled)

    def test_page_restores_durable_job_description_and_provider_settings(self):
        app = AppTest.from_file(str(self.page_path), default_timeout=15)
        app.session_state["resume_job_description"] = "Senior Python role using AWS."
        app.session_state["resume_provider_base_url"] = "https://provider.example/v1"
        app.session_state["resume_provider_model"] = "example-model"

        app.run()

        self.assertEqual(app.exception, [])
        self.assertEqual(app.text_area[0].value, "Senior Python role using AWS.")
        inputs = {item.label: item for item in app.text_input}
        self.assertEqual(
            inputs["OpenAI-compatible base URL"].value,
            "https://provider.example/v1",
        )
        self.assertEqual(inputs["Model"].value, "example-model")

    def test_page_shows_renderable_unvalidated_draft_from_session(self):
        app = AppTest.from_file(str(self.page_path), default_timeout=15)
        data = valid_tailored_resume()
        data["professional_summary"] = "Engineer with 19 years of experience"
        app.session_state["resume_rejected_output"] = data
        app.session_state["resume_draft_data"] = data
        app.session_state["resume_draft_docx"] = b"draft-docx"
        app.session_state["resume_draft_pdf"] = b"draft-pdf"

        app.run()

        self.assertEqual(app.exception, [])
        self.assertIn(
            "Unvalidated resume draft",
            [subheader.value for subheader in app.subheader],
        )
        self.assertIn(
            "Unvalidated resume preview",
            [text_area.label for text_area in app.text_area],
        )
        self.assertIn("PDF preview", [subheader.value for subheader in app.subheader])
        self.assertIn("ATS review", [subheader.value for subheader in app.subheader])
        self.assertIn("Resume comparison", [subheader.value for subheader in app.subheader])
        self.assertTrue(
            any("JD requirement coverage" in item.value for item in app.markdown)
        )


if __name__ == "__main__":
    unittest.main()

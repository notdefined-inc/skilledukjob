import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest


class JobsPageTests(unittest.TestCase):
    def setUp(self):
        self.page_path = Path(__file__).parents[1] / "pages" / "2_Jobs.py"

    def test_page_explains_missing_credentials_without_exposing_values(self):
        app = AppTest.from_file(str(self.page_path), default_timeout=15)
        app.secrets["adzuna"] = {}
        app.run()

        self.assertEqual(app.exception, [])
        self.assertEqual(app.title[0].value, "UK Technology Jobs")
        warnings = [element.value.lower() for element in app.warning]
        self.assertTrue(
            any("credentials are not configured" in message for message in warnings)
        )
        rendered = " ".join(element.value for element in app.markdown)
        self.assertNotIn("app_key=", rendered)

    def test_configured_page_renders_search_controls_without_calling_api(self):
        app = AppTest.from_file(str(self.page_path), default_timeout=15)
        app.secrets["adzuna"] = {
            "app_id": "test-app-id",
            "app_key": "test-secret-key",
        }

        app.run()

        self.assertEqual(app.exception, [])
        self.assertEqual(app.text_input[0].label, "Job keywords")
        self.assertEqual(app.text_input[1].label, "Location")
        self.assertEqual(app.number_input[0].label, "Minimum salary")
        self.assertEqual(app.button[0].label, "Search current jobs")
        self.assertIn("Jobs by Adzuna", " ".join(x.value for x in app.markdown))

    def test_page_restores_durable_search_values_after_widget_cleanup(self):
        app = AppTest.from_file(str(self.page_path), default_timeout=15)
        app.secrets["adzuna"] = {
            "app_id": "test-app-id",
            "app_key": "test-secret-key",
        }
        app.session_state["jobs_keywords"] = "cloud platform engineer"
        app.session_state["jobs_location"] = "Manchester"

        app.run()

        self.assertEqual(app.exception, [])
        self.assertEqual(app.text_input[0].value, "cloud platform engineer")
        self.assertEqual(app.text_input[1].value, "Manchester")


if __name__ == "__main__":
    unittest.main()

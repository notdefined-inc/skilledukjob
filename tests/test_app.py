import json
import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest


class SponsorBrowserAppTests(unittest.TestCase):
    def test_app_renders_core_controls_and_register_disclaimer(self):
        app_path = Path(__file__).parents[1] / "app.py"

        app = AppTest.from_file(str(app_path), default_timeout=15).run()

        self.assertEqual(app.exception, [])
        self.assertEqual(app.title[0].value, "UK Sponsor Browser")
        self.assertEqual(len(app.get("component_instance")), 1)
        self.assertEqual(app.multiselect[0].label, "Visa route")
        self.assertEqual(app.multiselect[4].label, "IT sector evidence")
        self.assertIn("not a vacancy list", app.warning[0].value.lower())
        self.assertEqual(app.expander[0].label, "What do these fields mean?")
        field_guide = " ".join(element.value for element in app.markdown)
        self.assertIn("A rating", field_guide)
        self.assertIn("B rating", field_guide)
        self.assertIn("Provisional", field_guide)
        self.assertIn("Skilled Worker", field_guide)

    def test_app_configures_google_style_organisation_autocomplete(self):
        app_path = Path(__file__).parents[1] / "app.py"
        app = AppTest.from_file(str(app_path), default_timeout=15).run()

        component = app.get("component_instance")[0]
        arguments = json.loads(component.json_args)

        self.assertEqual(app.exception, [])
        self.assertEqual(arguments["label"], "Search organisation")
        self.assertIn("Start typing", arguments["placeholder"])
        self.assertEqual(arguments["debounce"], 200)


if __name__ == "__main__":
    unittest.main()

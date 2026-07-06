import importlib
import importlib.util
import unittest


class ResumeComparisonTests(unittest.TestCase):
    def test_comparison_normalizes_keywords_and_escapes_html(self):
        self.assertIsNotNone(importlib.util.find_spec("resume_compare"))
        resume_compare = importlib.import_module("resume_compare")
        requirements = [
            {"requirement": "Javascript", "status": "supported"},
            {"requirement": "React JS", "status": "supported"},
            {"requirement": "CSS3", "status": "supported"},
            {"requirement": "Figma", "status": "unsupported"},
        ]

        result = resume_compare.build_resume_comparison(
            "Built React.js and JavaScript interfaces <script>alert(1)</script>",
            "SKILLS\nReact.js, JavaScript, CSS3",
            requirements,
        )

        self.assertEqual(result["matched"], ["Javascript", "React JS", "CSS3"])
        self.assertEqual(result["missing"], ["Figma"])
        self.assertIn('class="resume-match"', result["suggested_html"])
        self.assertNotIn("<script>", result["source_html"])
        self.assertIn("&lt;script&gt;", result["source_html"])


if __name__ == "__main__":
    unittest.main()

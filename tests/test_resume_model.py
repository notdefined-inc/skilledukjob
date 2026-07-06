import inspect
import unittest

import resume_model
from resume_model import (
    ResumeValidationError,
    build_tailoring_request,
    validate_tailored_resume,
)


SOURCE_RESUME = """Jane Example
jane@example.com | 07123456789 | London
Software Engineer, Acme Ltd, January 2022 - Present
Improved API latency by 30% using Python and AWS.
Built data pipelines using Python and SQL.
Skills: Python, SQL, AWS
BSc Computer Science, Example University, 2021
"""

JOB_DESCRIPTION = """Senior Python Engineer
Build cloud services using Python, AWS, Docker and SQL.
Improve API performance and data pipelines.
"""


def valid_tailored_resume():
    return {
        "target_role": "Senior Python Engineer",
        "contact": {
            "name": "Jane Example",
            "email": "jane@example.com",
            "phone": "07123456789",
            "location": "London",
            "linkedin": "",
            "portfolio": "",
        },
        "professional_summary": (
            "Software engineer focused on Python cloud services, API performance and data pipelines."
        ),
        "professional_summary_evidence": [
            "Improved API latency by 30% using Python and AWS.",
            "Built data pipelines using Python and SQL.",
        ],
        "skills": [
            {"name": "Python", "evidence": "Skills: Python, SQL, AWS"},
            {"name": "AWS", "evidence": "Improved API latency by 30% using Python and AWS."},
            {"name": "SQL", "evidence": "Built data pipelines using Python and SQL."},
        ],
        "experience": [
            {
                "company": "Acme Ltd",
                "title": "Software Engineer",
                "location": "",
                "start_date": "January 2022",
                "end_date": "Present",
                "bullets": [
                    {
                        "text": "Improved API latency by 30% using Python and AWS.",
                        "evidence": "Improved API latency by 30% using Python and AWS.",
                    },
                    {
                        "text": "Built Python and SQL data pipelines.",
                        "evidence": "Built data pipelines using Python and SQL.",
                    },
                ],
            }
        ],
        "education": [
            {
                "institution": "Example University",
                "qualification": "BSc Computer Science",
                "location": "",
                "start_date": "",
                "end_date": "2021",
            }
        ],
        "certifications": [],
        "projects": [],
        "job_keywords": ["Python", "AWS", "Docker", "SQL"],
        "jd_requirements": [
            {
                "requirement": "Python",
                "category": "hard_skill",
                "status": "supported",
                "evidence": "Skills: Python, SQL, AWS",
            },
            {
                "requirement": "AWS",
                "category": "hard_skill",
                "status": "supported",
                "evidence": "Improved API latency by 30% using Python and AWS.",
            },
            {
                "requirement": "Docker",
                "category": "hard_skill",
                "status": "unsupported",
                "evidence": "",
            },
            {
                "requirement": "SQL",
                "category": "hard_skill",
                "status": "supported",
                "evidence": "Built data pipelines using Python and SQL.",
            },
        ],
        "missing_requirements": ["Docker"],
        "warnings": [],
    }


class ResumeModelTests(unittest.TestCase):
    def test_sanitizes_unsupported_inferred_experience_duration_without_mutating_raw(self):
        self.assertTrue(hasattr(resume_model, "sanitize_generated_claims"))
        data = valid_tailored_resume()
        data["professional_summary"] = (
            "Software engineer with 19 years of experience building APIs."
        )

        cleaned = resume_model.sanitize_generated_claims(data, SOURCE_RESUME)

        self.assertIn("19 years", data["professional_summary"])
        self.assertNotIn("19", cleaned["professional_summary"])
        self.assertIn("experience building APIs", cleaned["professional_summary"])
        self.assertTrue(
            any("19 years" in warning for warning in cleaned["warnings"])
        )

    def test_build_request_marks_uploaded_content_as_untrusted(self):
        self.assertIn(
            "requested_target_role", inspect.signature(build_tailoring_request).parameters
        )
        system_prompt, payload = build_tailoring_request(
            SOURCE_RESUME,
            JOB_DESCRIPTION,
            requested_target_role="Frontend Developer",
        )

        self.assertIn("untrusted", system_prompt.lower())
        self.assertIn("never invent", system_prompt.lower())
        self.assertIn("allowed_numeric_tokens", system_prompt)
        self.assertIn("every material requirement", system_prompt.lower())
        self.assertIn("10 to 50", system_prompt)
        self.assertEqual(payload["resume_text"], SOURCE_RESUME.strip())
        self.assertEqual(payload["job_description"], JOB_DESCRIPTION.strip())
        self.assertEqual(payload["requested_target_role"], "Frontend Developer")
        self.assertEqual(
            payload.get("allowed_numeric_tokens"),
            ["07123456789", "2022", "30%", "2021"],
        )

    def test_validates_grounded_resume_and_scores_missing_keyword(self):
        assessment = validate_tailored_resume(
            valid_tailored_resume(),
            source_resume=SOURCE_RESUME,
            job_description=JOB_DESCRIPTION,
        )

        self.assertLess(assessment.score, 98)
        self.assertFalse(assessment.target_met)
        self.assertIn("keyword_coverage", assessment.breakdown)
        self.assertIn("Docker", assessment.missing_requirements)
        self.assertEqual(len(assessment.data["jd_requirements"]), 4)

    def test_rejects_supported_jd_requirement_without_resume_evidence(self):
        data = valid_tailored_resume()
        data["jd_requirements"][2] = {
            "requirement": "Docker",
            "category": "hard_skill",
            "status": "supported",
            "evidence": "",
        }

        with self.assertRaisesRegex(ResumeValidationError, "jd_requirements"):
            validate_tailored_resume(
                data,
                source_resume=SOURCE_RESUME,
                job_description=JOB_DESCRIPTION,
            )

    def test_adds_supported_jd_skills_missing_from_generated_skills(self):
        self.assertTrue(hasattr(resume_model, "complete_supported_skills"))
        data = valid_tailored_resume()
        data["skills"] = [
            skill for skill in data["skills"] if skill["name"] != "Python"
        ]

        completed = resume_model.complete_supported_skills(data)

        self.assertNotIn("Python", [skill["name"] for skill in data["skills"]])
        self.assertIn("Python", [skill["name"] for skill in completed["skills"]])
        python = next(skill for skill in completed["skills"] if skill["name"] == "Python")
        self.assertEqual(python["evidence"], "Skills: Python, SQL, AWS")

    def test_rejects_bullet_without_source_evidence(self):
        data = valid_tailored_resume()
        data["experience"][0]["bullets"][0]["evidence"] = "Managed Kubernetes clusters"

        with self.assertRaisesRegex(ResumeValidationError, "evidence"):
            validate_tailored_resume(
                data,
                source_resume=SOURCE_RESUME,
                job_description=JOB_DESCRIPTION,
            )

    def test_rejects_new_numeric_achievement(self):
        data = valid_tailored_resume()
        data["experience"][0]["bullets"][0]["text"] = (
            "Improved API latency by 40% using Python and AWS."
        )

        with self.assertRaisesRegex(ResumeValidationError, "numeric") as raised:
            validate_tailored_resume(
                data,
                source_resume=SOURCE_RESUME,
                job_description=JOB_DESCRIPTION,
            )
        self.assertIn("40%", str(raised.exception))
        self.assertIs(getattr(raised.exception, "generated_data", None), data)

    def test_rejects_summary_without_source_evidence(self):
        data = valid_tailored_resume()
        data["professional_summary_evidence"] = ["Led Kubernetes engineering teams"]

        with self.assertRaisesRegex(ResumeValidationError, "summary evidence"):
            validate_tailored_resume(
                data,
                source_resume=SOURCE_RESUME,
                job_description=JOB_DESCRIPTION,
            )


if __name__ == "__main__":
    unittest.main()

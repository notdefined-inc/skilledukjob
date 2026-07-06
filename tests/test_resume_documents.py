import io
import unittest
import zipfile

from docx import Document
from docx.enum.text import WD_PARAGRAPH_ALIGNMENT

from resume_documents import (
    build_resume_docx,
    build_resume_pdf,
    verify_generated_documents,
)
from resume_extractor import extract_resume
from tests.test_resume_model import valid_tailored_resume


class ResumeDocumentTests(unittest.TestCase):
    def test_docx_is_single_column_text_first_and_metadata_scrubbed(self):
        data = valid_tailored_resume()

        content = build_resume_docx(data)

        document = Document(io.BytesIO(content))
        extracted = extract_resume("tailored.docx", content).text
        self.assertEqual(document.tables, [])
        self.assertEqual(document.styles["Normal"].font.name, "Arial")
        self.assertEqual(document.paragraphs[0].alignment, WD_PARAGRAPH_ALIGNMENT.LEFT)
        self.assertTrue(
            all(
                paragraph.alignment != WD_PARAGRAPH_ALIGNMENT.JUSTIFY
                for paragraph in document.paragraphs
            )
        )
        self.assertEqual(document.sections[0].top_margin.inches, 1.0)
        self.assertFalse(any(p.text.strip() for p in document.sections[0].header.paragraphs))
        self.assertFalse(any(p.text.strip() for p in document.sections[0].footer.paragraphs))
        self.assertIn("Jane Example", extracted)
        self.assertIn("PROFESSIONAL SUMMARY", extracted)
        self.assertIn("Acme Ltd", extracted)
        self.assertNotIn("exact source quote", extracted)
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            core = archive.read("docProps/core.xml").decode("utf-8")
        self.assertNotIn("python-docx", core)

    def test_pdf_is_text_based_and_contains_standard_sections(self):
        content = build_resume_pdf(valid_tailored_resume())

        extracted = extract_resume("tailored.pdf", content).text

        self.assertIn("Jane Example", extracted)
        self.assertIn("PROFESSIONAL SUMMARY", extracted)
        self.assertIn("EXPERIENCE", extracted)
        self.assertIn("Example University", extracted)

    def test_round_trip_verification_accepts_both_outputs(self):
        data = valid_tailored_resume()
        docx_content = build_resume_docx(data)
        pdf_content = build_resume_pdf(data)

        result = verify_generated_documents(docx_content, pdf_content, data)

        self.assertTrue(result.docx_verified)
        self.assertTrue(result.pdf_verified)
        self.assertGreater(result.checked_markers, 3)


if __name__ == "__main__":
    unittest.main()

import io
import unittest

from docx import Document
from reportlab.pdfgen import canvas

from resume_extractor import ResumeExtractionError, extract_resume


class ResumeExtractorTests(unittest.TestCase):
    def test_extracts_utf8_text_file(self):
        result = extract_resume("resume.txt", "Jane Example\nPython engineer".encode())

        self.assertEqual(result.file_type, "txt")
        self.assertIn("Python engineer", result.text)

    def test_extracts_docx_body_tables_headers_and_footers(self):
        document = Document()
        document.sections[0].header.paragraphs[0].text = "jane@example.com"
        document.add_paragraph("Jane Example")
        table = document.add_table(rows=1, cols=1)
        table.cell(0, 0).text = "Python | SQL"
        document.sections[0].footer.paragraphs[0].text = "London"
        buffer = io.BytesIO()
        document.save(buffer)

        result = extract_resume("resume.docx", buffer.getvalue())

        self.assertIn("jane@example.com", result.text)
        self.assertIn("Jane Example", result.text)
        self.assertIn("Python | SQL", result.text)
        self.assertIn("London", result.text)

    def test_extracts_text_based_pdf(self):
        buffer = io.BytesIO()
        pdf = canvas.Canvas(buffer)
        pdf.drawString(72, 760, "Jane Example - Software Engineer")
        pdf.drawString(72, 740, "Built reliable Python services")
        pdf.save()

        result = extract_resume("resume.pdf", buffer.getvalue())

        self.assertEqual(result.file_type, "pdf")
        self.assertEqual(result.page_count, 1)
        self.assertIn("Built reliable Python services", result.text)

    def test_rejects_textless_pdf_with_scanning_guidance(self):
        buffer = io.BytesIO()
        pdf = canvas.Canvas(buffer)
        pdf.showPage()
        pdf.save()

        with self.assertRaisesRegex(ResumeExtractionError, "scanned"):
            extract_resume("resume.pdf", buffer.getvalue())

    def test_rejects_unsupported_or_oversized_files(self):
        with self.assertRaisesRegex(ResumeExtractionError, "PDF, DOCX or TXT"):
            extract_resume("resume.rtf", b"plain text")
        with self.assertRaisesRegex(ResumeExtractionError, "10 bytes"):
            extract_resume("resume.txt", b"x" * 11, max_bytes=10)


if __name__ == "__main__":
    unittest.main()

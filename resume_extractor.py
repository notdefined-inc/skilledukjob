import io
import zipfile
from dataclasses import dataclass
from pathlib import Path

from docx import Document
from pypdf import PdfReader


SUPPORTED_TYPES = {".pdf": "pdf", ".docx": "docx", ".txt": "txt"}


class ResumeExtractionError(ValueError):
    """Raised when an uploaded resume cannot be safely converted to text."""


@dataclass(frozen=True)
class ExtractedResume:
    filename: str
    file_type: str
    text: str
    page_count: int | None = None


def extract_resume(
    filename,
    content,
    *,
    max_bytes=5 * 1024 * 1024,
    max_chars=80_000,
    max_pdf_pages=25,
):
    safe_name = Path(str(filename or "")).name
    extension = Path(safe_name).suffix.casefold()
    if extension not in SUPPORTED_TYPES:
        raise ResumeExtractionError("Upload a PDF, DOCX or TXT resume")
    if not isinstance(content, (bytes, bytearray)) or not content:
        raise ResumeExtractionError("The uploaded resume is empty")
    if len(content) > max_bytes:
        limit_mb = max_bytes / (1024 * 1024)
        label = f"{limit_mb:g} MB" if limit_mb >= 1 else f"{max_bytes} bytes"
        raise ResumeExtractionError(f"The resume exceeds the {label} upload limit")

    file_type = SUPPORTED_TYPES[extension]
    if file_type == "txt":
        text = _extract_txt(content)
        page_count = None
    elif file_type == "docx":
        text = _extract_docx(content)
        page_count = None
    else:
        text, page_count = _extract_pdf(content, max_pdf_pages=max_pdf_pages)

    text = _normalize_text(text)
    if file_type == "pdf" and len(text) < 20:
        raise ResumeExtractionError(
            "The PDF appears scanned or image-only; upload a searchable PDF, DOCX or TXT file"
        )
    if not text:
        raise ResumeExtractionError("No readable text was found in the resume")
    if len(text) > max_chars:
        raise ResumeExtractionError(
            f"Extracted resume text exceeds the {max_chars:,}-character limit"
        )
    return ExtractedResume(
        filename=safe_name,
        file_type=file_type,
        text=text,
        page_count=page_count,
    )


def _extract_txt(content):
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            return bytes(content).decode(encoding)
        except UnicodeDecodeError:
            continue
    raise ResumeExtractionError("The TXT resume must use UTF-8 or Windows-1252 text")


def _extract_pdf(content, *, max_pdf_pages):
    try:
        reader = PdfReader(io.BytesIO(content))
        if reader.is_encrypted:
            raise ResumeExtractionError("Encrypted PDF resumes are not supported")
        if len(reader.pages) > max_pdf_pages:
            raise ResumeExtractionError(
                f"The PDF exceeds the {max_pdf_pages}-page processing limit"
            )
        text = "\n".join(page.extract_text() or "" for page in reader.pages)
        return text, len(reader.pages)
    except ResumeExtractionError:
        raise
    except Exception as error:
        raise ResumeExtractionError("The PDF could not be read") from error


def _extract_docx(content):
    _validate_docx_archive(content)
    try:
        document = Document(io.BytesIO(content))
    except Exception as error:
        raise ResumeExtractionError("The DOCX file could not be read") from error

    parts = []
    for section in document.sections:
        parts.extend(paragraph.text for paragraph in section.header.paragraphs)
    parts.extend(paragraph.text for paragraph in document.paragraphs)
    for table in document.tables:
        for row in table.rows:
            parts.append(" | ".join(cell.text for cell in row.cells))
    for section in document.sections:
        parts.extend(paragraph.text for paragraph in section.footer.paragraphs)
    return "\n".join(parts)


def _validate_docx_archive(content):
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            members = archive.infolist()
            if len(members) > 5_000:
                raise ResumeExtractionError("The DOCX contains too many internal files")
            if sum(member.file_size for member in members) > 50 * 1024 * 1024:
                raise ResumeExtractionError("The expanded DOCX is too large to process")
            if "word/document.xml" not in archive.namelist():
                raise ResumeExtractionError("The uploaded file is not a valid DOCX")
    except ResumeExtractionError:
        raise
    except (OSError, zipfile.BadZipFile) as error:
        raise ResumeExtractionError("The uploaded file is not a valid DOCX") from error


def _normalize_text(text):
    lines = []
    for raw_line in str(text or "").replace("\x00", "").splitlines():
        line = " ".join(raw_line.split())
        if line:
            lines.append(line)
    return "\n".join(lines).strip()

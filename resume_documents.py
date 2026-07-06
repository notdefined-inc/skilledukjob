import html
import io
import re
from dataclasses import dataclass

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_LINE_SPACING, WD_PARAGRAPH_ALIGNMENT
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import ListFlowable, ListItem, Paragraph, SimpleDocTemplate, Spacer

from resume_extractor import extract_resume


class ResumeDocumentError(ValueError):
    """Raised when deterministic resume generation or verification fails."""


@dataclass(frozen=True)
class DocumentVerification:
    docx_verified: bool
    pdf_verified: bool
    checked_markers: int


def build_resume_docx(data):
    document = Document()
    _configure_docx(document)
    _add_docx_identity(document, data)
    _add_docx_section(document, "PROFESSIONAL SUMMARY")
    _add_docx_body(document, data["professional_summary"])
    _add_docx_section(document, "SKILLS")
    _add_docx_body(
        document,
        ", ".join(skill["name"] for skill in data.get("skills", [])),
    )

    _add_docx_section(document, "EXPERIENCE")
    for role in data.get("experience", []):
        heading = document.add_paragraph()
        heading.paragraph_format.space_before = Pt(4)
        heading.paragraph_format.space_after = Pt(1)
        heading.paragraph_format.keep_with_next = True
        run = heading.add_run(
            " | ".join(value for value in (role.get("title"), role.get("company")) if value)
        )
        _set_docx_font(run, size=11, bold=True)
        meta = " | ".join(
            value
            for value in (
                role.get("location"),
                _date_range(role.get("start_date"), role.get("end_date")),
            )
            if value
        )
        if meta:
            paragraph = document.add_paragraph()
            paragraph.paragraph_format.space_after = Pt(2)
            paragraph.paragraph_format.keep_with_next = True
            run = paragraph.add_run(meta)
            _set_docx_font(run, size=9.5, italic=True)
        for bullet in role.get("bullets", []):
            _add_docx_bullet(document, bullet.get("text", ""))

    if data.get("projects"):
        _add_docx_section(document, "PROJECTS")
        for project in data["projects"]:
            paragraph = document.add_paragraph()
            paragraph.paragraph_format.space_after = Pt(2)
            paragraph.paragraph_format.keep_with_next = True
            run = paragraph.add_run(project.get("name", ""))
            _set_docx_font(run, size=11, bold=True)
            for bullet in project.get("bullets", []):
                _add_docx_bullet(document, bullet.get("text", ""))

    if data.get("education"):
        _add_docx_section(document, "EDUCATION")
        for item in data["education"]:
            text = " | ".join(
                value
                for value in (
                    item.get("qualification"),
                    item.get("institution"),
                    item.get("location"),
                    _date_range(item.get("start_date"), item.get("end_date")),
                )
                if value
            )
            _add_docx_body(document, text, after=2)

    if data.get("certifications"):
        _add_docx_section(document, "CERTIFICATIONS")
        for certification in data["certifications"]:
            _add_docx_bullet(document, certification)

    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def build_resume_pdf(data):
    buffer = io.BytesIO()
    pdf = SimpleDocTemplate(
        buffer,
        pagesize=LETTER,
        rightMargin=inch,
        leftMargin=inch,
        topMargin=inch,
        bottomMargin=inch,
        title=f"{data['contact'].get('name', '')} - Resume",
        author="",
        creator="",
    )
    styles = _pdf_styles()
    story = []
    contact = data["contact"]
    story.append(Paragraph(_safe(contact.get("name", "")), styles["ResumeName"]))
    if data.get("target_role"):
        story.append(Paragraph(_safe(data["target_role"]), styles["ResumeTarget"]))
    contact_line = " | ".join(
        contact.get(key, "")
        for key in ("email", "phone", "location", "linkedin", "portfolio")
        if contact.get(key)
    )
    if contact_line:
        story.append(Paragraph(_safe(contact_line), styles["ResumeContact"]))

    _pdf_section(story, styles, "PROFESSIONAL SUMMARY")
    story.append(Paragraph(_safe(data["professional_summary"]), styles["ResumeBody"]))
    _pdf_section(story, styles, "SKILLS")
    story.append(
        Paragraph(
            _safe(", ".join(skill["name"] for skill in data.get("skills", []))),
            styles["ResumeBody"],
        )
    )
    _pdf_section(story, styles, "EXPERIENCE")
    for role in data.get("experience", []):
        story.append(
            Paragraph(
                "<b>"
                + _safe(
                    " | ".join(
                        value
                        for value in (role.get("title"), role.get("company"))
                        if value
                    )
                )
                + "</b>",
                styles["ResumeRole"],
            )
        )
        meta = " | ".join(
            value
            for value in (
                role.get("location"),
                _date_range(role.get("start_date"), role.get("end_date")),
            )
            if value
        )
        if meta:
            story.append(Paragraph(_safe(meta), styles["ResumeMeta"]))
        _pdf_bullets(story, styles, [b.get("text", "") for b in role.get("bullets", [])])

    if data.get("projects"):
        _pdf_section(story, styles, "PROJECTS")
        for project in data["projects"]:
            story.append(
                Paragraph("<b>" + _safe(project.get("name", "")) + "</b>", styles["ResumeRole"])
            )
            _pdf_bullets(
                story,
                styles,
                [bullet.get("text", "") for bullet in project.get("bullets", [])],
            )

    if data.get("education"):
        _pdf_section(story, styles, "EDUCATION")
        for item in data["education"]:
            text = " | ".join(
                value
                for value in (
                    item.get("qualification"),
                    item.get("institution"),
                    item.get("location"),
                    _date_range(item.get("start_date"), item.get("end_date")),
                )
                if value
            )
            story.append(Paragraph(_safe(text), styles["ResumeBody"]))

    if data.get("certifications"):
        _pdf_section(story, styles, "CERTIFICATIONS")
        _pdf_bullets(story, styles, data["certifications"])

    pdf.build(story)
    return buffer.getvalue()


def verify_generated_documents(docx_content, pdf_content, data):
    docx_text = extract_resume("tailored-resume.docx", docx_content).text
    pdf_text = extract_resume("tailored-resume.pdf", pdf_content).text
    markers = _verification_markers(data)
    missing_docx = [marker for marker in markers if _normalize(marker) not in _normalize(docx_text)]
    missing_pdf = [marker for marker in markers if _normalize(marker) not in _normalize(pdf_text)]
    if missing_docx or missing_pdf:
        raise ResumeDocumentError("Generated resume failed round-trip text verification")
    return DocumentVerification(True, True, len(markers))


def _configure_docx(document):
    section = document.sections[0]
    section.start_type = WD_SECTION.NEW_PAGE
    section.page_width = Inches(8.5)
    section.page_height = Inches(11)
    section.top_margin = Inches(1)
    section.right_margin = Inches(1)
    section.bottom_margin = Inches(1)
    section.left_margin = Inches(1)
    section.header_distance = Inches(0.492)
    section.footer_distance = Inches(0.492)

    normal = document.styles["Normal"]
    normal.font.name = "Arial"
    normal._element.rPr.rFonts.set(qn("w:ascii"), "Arial")
    normal._element.rPr.rFonts.set(qn("w:hAnsi"), "Arial")
    normal.font.size = Pt(11)
    normal.paragraph_format.space_before = Pt(0)
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.line_spacing = 1.25

    if "Resume Section" not in [style.name for style in document.styles]:
        section_style = document.styles.add_style("Resume Section", WD_STYLE_TYPE.PARAGRAPH)
    else:
        section_style = document.styles["Resume Section"]
    section_style.base_style = normal
    section_style.font.name = "Arial"
    section_style._element.rPr.rFonts.set(qn("w:ascii"), "Arial")
    section_style._element.rPr.rFonts.set(qn("w:hAnsi"), "Arial")
    section_style.font.size = Pt(13)
    section_style.font.bold = True
    section_style.font.color.rgb = RGBColor(0, 0, 0)
    section_style.paragraph_format.space_before = Pt(14)
    section_style.paragraph_format.space_after = Pt(7)
    section_style.paragraph_format.keep_with_next = True

    bullet = document.styles["List Bullet"]
    bullet.font.name = "Arial"
    bullet._element.rPr.rFonts.set(qn("w:ascii"), "Arial")
    bullet._element.rPr.rFonts.set(qn("w:hAnsi"), "Arial")
    bullet.font.size = Pt(11)
    bullet.paragraph_format.left_indent = Inches(0.375)
    bullet.paragraph_format.first_line_indent = Inches(-0.188)
    bullet.paragraph_format.space_after = Pt(4)
    bullet.paragraph_format.line_spacing = 1.25

    properties = document.core_properties
    properties.author = ""
    properties.last_modified_by = ""
    properties.comments = ""
    properties.keywords = ""
    properties.subject = ""


def _add_docx_identity(document, data):
    contact = data["contact"]
    name = document.add_paragraph()
    name.alignment = WD_PARAGRAPH_ALIGNMENT.LEFT
    name.paragraph_format.space_after = Pt(2)
    run = name.add_run(contact.get("name", ""))
    _set_docx_font(run, size=18, bold=True)
    if data.get("target_role"):
        target = document.add_paragraph()
        target.alignment = WD_PARAGRAPH_ALIGNMENT.LEFT
        target.paragraph_format.space_after = Pt(2)
        run = target.add_run(data["target_role"])
        _set_docx_font(run, size=11, bold=True)
    values = [
        contact.get(key, "")
        for key in ("email", "phone", "location", "linkedin", "portfolio")
        if contact.get(key)
    ]
    if values:
        line = document.add_paragraph()
        line.alignment = WD_PARAGRAPH_ALIGNMENT.LEFT
        line.paragraph_format.space_after = Pt(8)
        run = line.add_run(" | ".join(values))
        _set_docx_font(run, size=9)


def _add_docx_section(document, title):
    paragraph = document.add_paragraph(style="Resume Section")
    paragraph.add_run(title)


def _add_docx_body(document, text, *, after=6):
    paragraph = document.add_paragraph()
    paragraph.paragraph_format.space_after = Pt(after)
    run = paragraph.add_run(str(text or ""))
    _set_docx_font(run, size=11)


def _add_docx_bullet(document, text):
    paragraph = document.add_paragraph(style="List Bullet")
    paragraph.paragraph_format.keep_together = True
    run = paragraph.add_run(str(text or ""))
    _set_docx_font(run, size=11)


def _set_docx_font(run, *, size, bold=None, italic=None):
    run.font.name = "Arial"
    run._element.rPr.rFonts.set(qn("w:ascii"), "Arial")
    run._element.rPr.rFonts.set(qn("w:hAnsi"), "Arial")
    run.font.size = Pt(size)
    run.font.color.rgb = RGBColor(0, 0, 0)
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic


def _pdf_styles():
    styles = getSampleStyleSheet()
    return {
        "ResumeName": ParagraphStyle(
            "ResumeName",
            parent=styles["Normal"],
            fontName="Helvetica-Bold",
            fontSize=18,
            leading=21,
            alignment=TA_LEFT,
            spaceAfter=2,
            textColor="#000000",
        ),
        "ResumeTarget": ParagraphStyle(
            "ResumeTarget",
            parent=styles["Normal"],
            fontName="Helvetica-Bold",
            fontSize=11,
            leading=14,
            alignment=TA_LEFT,
            spaceAfter=2,
        ),
        "ResumeContact": ParagraphStyle(
            "ResumeContact",
            parent=styles["Normal"],
            fontName="Helvetica",
            fontSize=9,
            leading=12,
            alignment=TA_LEFT,
            spaceAfter=8,
        ),
        "ResumeSection": ParagraphStyle(
            "ResumeSection",
            parent=styles["Normal"],
            fontName="Helvetica-Bold",
            fontSize=13,
            leading=16,
            alignment=TA_LEFT,
            spaceBefore=14,
            spaceAfter=7,
            keepWithNext=True,
        ),
        "ResumeBody": ParagraphStyle(
            "ResumeBody",
            parent=styles["Normal"],
            fontName="Helvetica",
            fontSize=11,
            leading=13.75,
            alignment=TA_LEFT,
            spaceAfter=6,
        ),
        "ResumeRole": ParagraphStyle(
            "ResumeRole",
            parent=styles["Normal"],
            fontName="Helvetica",
            fontSize=11,
            leading=13.75,
            spaceBefore=4,
            spaceAfter=1,
            keepWithNext=True,
        ),
        "ResumeMeta": ParagraphStyle(
            "ResumeMeta",
            parent=styles["Normal"],
            fontName="Helvetica-Oblique",
            fontSize=9.5,
            leading=12,
            spaceAfter=2,
            keepWithNext=True,
        ),
        "ResumeBullet": ParagraphStyle(
            "ResumeBullet",
            parent=styles["Normal"],
            fontName="Helvetica",
            fontSize=11,
            leading=13.75,
            leftIndent=0,
            spaceAfter=4,
        ),
    }


def _pdf_section(story, styles, title):
    story.append(Paragraph(_safe(title), styles["ResumeSection"]))


def _pdf_bullets(story, styles, bullets):
    items = [
        ListItem(Paragraph(_safe(text), styles["ResumeBullet"]), leftIndent=0)
        for text in bullets
        if str(text).strip()
    ]
    if items:
        story.append(
            ListFlowable(
                items,
                bulletType="bullet",
                start="circle",
                leftIndent=0.375 * inch,
                bulletFontName="Helvetica",
                bulletFontSize=8,
                bulletOffsetY=1,
                spaceAfter=2,
            )
        )


def _verification_markers(data):
    markers = [
        data["contact"].get("name", ""),
        "PROFESSIONAL SUMMARY",
        "SKILLS",
        "EXPERIENCE",
    ]
    if data.get("skills"):
        markers.append(data["skills"][0].get("name", ""))
    if data.get("experience"):
        markers.extend(
            [
                data["experience"][0].get("title", ""),
                data["experience"][0].get("company", ""),
            ]
        )
    if data.get("education"):
        markers.append(data["education"][0].get("institution", ""))
    return [marker for marker in markers if marker]


def _date_range(start, end):
    values = [value for value in (start, end) if value]
    return " - ".join(values)


def _safe(value):
    return html.escape(str(value or ""), quote=False)


def _normalize(value):
    return " ".join(re.findall(r"[a-z0-9]+", str(value).casefold()))

import copy
from dataclasses import dataclass

from resume_documents import (
    build_resume_docx,
    build_resume_pdf,
    verify_generated_documents,
)
from resume_model import (
    ResumeValidationError,
    build_tailoring_request,
    complete_supported_skills,
    sanitize_generated_claims,
    validate_tailored_resume,
)


@dataclass(frozen=True)
class ResumePackage:
    assessment: object
    docx_content: bytes
    pdf_content: bytes
    verification: object


def generate_resume_package(
    client,
    *,
    source_resume,
    job_description,
    requested_target_role="",
    verified_achievements="",
):
    evidence_source = str(source_resume or "").strip()
    achievements = str(verified_achievements or "").strip()
    if achievements:
        evidence_source += (
            "\n\nUSER-VERIFIED ADDITIONAL ACHIEVEMENTS\n" + achievements
        )
    system_prompt, payload = build_tailoring_request(
        evidence_source,
        job_description,
        requested_target_role=requested_target_role,
    )
    generated = client.complete_json(
        system_prompt=system_prompt,
        user_payload=payload,
    )
    prepared = sanitize_generated_claims(generated, evidence_source)
    if str(requested_target_role or "").strip():
        prepared = copy.deepcopy(prepared)
        prepared["target_role"] = str(requested_target_role).strip()
    prepared = complete_supported_skills(prepared)
    try:
        assessment = validate_tailored_resume(
            prepared,
            source_resume=evidence_source,
            job_description=job_description,
            requested_target_role=requested_target_role,
        )
    except ResumeValidationError as error:
        error.raw_generated_data = generated
        if error.renderable:
            error.docx_content = build_resume_docx(prepared)
            error.pdf_content = build_resume_pdf(prepared)
            error.verification = verify_generated_documents(
                error.docx_content,
                error.pdf_content,
                prepared,
            )
        raise
    docx_content = build_resume_docx(assessment.data)
    pdf_content = build_resume_pdf(assessment.data)
    verification = verify_generated_documents(
        docx_content,
        pdf_content,
        assessment.data,
    )
    return ResumePackage(
        assessment=assessment,
        docx_content=docx_content,
        pdf_content=pdf_content,
        verification=verification,
    )

import base64
import hashlib
import html
import json
import re

import pandas as pd
import streamlit as st

from openai_compatible import (
    OpenAICompatibleClient,
    OpenAICompatibleConfig,
    OpenAICompatibleError,
)
from resume_documents import (
    ResumeDocumentError,
)
from resume_ats import analyze_resume
from resume_compare import build_resume_comparison
from resume_extractor import ResumeExtractionError, extract_resume
from resume_model import (
    ResumeValidationError,
    resume_plain_text,
)
from resume_service import generate_resume_package


st.set_page_config(page_title="ATS Resume Maker", page_icon="📄", layout="wide")


def restore_widget(name, default):
    durable_key = f"resume_{name}"
    widget_key = f"_resume_{name}"
    if durable_key not in st.session_state:
        st.session_state[durable_key] = default
    st.session_state[widget_key] = st.session_state[durable_key]
    return widget_key


def store_widget(name):
    st.session_state[f"resume_{name}"] = st.session_state[f"_resume_{name}"]


def clear_generated_resume():
    for key in (
        "resume_generated_data",
        "resume_generated_docx",
        "resume_generated_pdf",
        "resume_generated_score",
        "resume_generated_breakdown",
        "resume_generated_warnings",
        "resume_generated_missing",
        "resume_rejected_output",
        "resume_draft_data",
        "resume_draft_docx",
        "resume_draft_pdf",
        "resume_draft_error",
    ):
        st.session_state.pop(key, None)


def safe_download_stem(name):
    stem = re.sub(r"[^a-zA-Z0-9]+", "-", str(name or "tailored-resume")).strip("-")
    return (stem or "tailored-resume")[:80].lower()


def render_pdf_preview(content):
    encoded = base64.b64encode(content).decode("ascii")
    st.subheader("PDF preview")
    st.markdown(
        '<iframe title="Generated resume PDF preview" '
        f'src="data:application/pdf;base64,{encoded}#toolbar=0" '
        'width="100%" height="850" style="border:1px solid #d9d9d9"></iframe>',
        unsafe_allow_html=True,
    )


def render_ats_review(data, description):
    analysis = analyze_resume(data, description)
    st.subheader("ATS review")
    supported_col, gaps_col, results_col, words_col = st.columns(4)
    supported_col.metric("Supported JD requirements", len(analysis["supported_requirements"]))
    gaps_col.metric("Unsupported JD requirements", len(analysis["unsupported_requirements"]))
    results_col.metric("Measurable result bullets", analysis["measurable_results"])
    words_col.metric("Resume words", analysis["word_count"])
    if analysis["unsupported_requirements"]:
        st.warning(
            "Not evidenced in the uploaded resume: "
            + "; ".join(analysis["unsupported_requirements"])
        )
    st.markdown("#### JD requirement coverage")
    st.dataframe(
        pd.DataFrame(
            [
                {
                    "Requirement": item.get("requirement", ""),
                    "Category": str(item.get("category", "")).replace("_", " ").title(),
                    "Status": str(item.get("status", "")).title(),
                    "Resume evidence": item.get("evidence", "") or "Not found",
                }
                for item in data.get("jd_requirements", [])
                if isinstance(item, dict)
            ]
        ),
        hide_index=True,
        width="stretch",
    )
    st.markdown("#### ATS checks")
    st.dataframe(
        pd.DataFrame(
            [
                {
                    "Category": check["category"],
                    "Status": check["status"].title(),
                    "Finding": check["message"],
                }
                for check in analysis["checks"]
            ]
        ),
        hide_index=True,
        width="stretch",
    )


def render_resume_comparison(source, suggested_data, achievements=""):
    source_value = str(source or "").strip()
    if str(achievements or "").strip():
        source_value += (
            "\n\nUSER-VERIFIED ADDITIONAL ACHIEVEMENTS\n"
            + str(achievements).strip()
        )
    suggested = resume_plain_text(suggested_data)
    comparison = build_resume_comparison(
        source_value,
        suggested,
        suggested_data.get("jd_requirements", []),
    )
    st.subheader("Resume comparison")
    st.caption(
        "Green text matches evidence-backed JD requirements. Red items are not "
        "supported by the supplied resume or verified achievement notes."
    )
    st.markdown(
        """
<style>
.resume-compare-panel {border:1px solid #d8dee4;border-radius:8px;padding:16px;
min-height:420px;white-space:pre-wrap;line-height:1.45;overflow-wrap:anywhere}
.resume-match {background:#c8f7d4;color:#14532d;border-radius:3px;padding:1px 2px}
.resume-gap {display:inline-block;background:#fee2e2;color:#991b1b;border:1px solid #fecaca;
border-radius:999px;padding:4px 9px;margin:3px;font-size:.88rem}
.resume-omitted {display:inline-block;background:#fef3c7;color:#92400e;border:1px solid #fde68a;
border-radius:999px;padding:4px 9px;margin:3px;font-size:.88rem}
</style>
""",
        unsafe_allow_html=True,
    )
    source_col, suggested_col = st.columns(2)
    with source_col:
        st.markdown("#### Uploaded resume")
        st.markdown(
            f'<div class="resume-compare-panel">{comparison["source_html"]}</div>',
            unsafe_allow_html=True,
        )
    with suggested_col:
        st.markdown("#### Suggested resume")
        st.markdown(
            f'<div class="resume-compare-panel">{comparison["suggested_html"]}</div>',
            unsafe_allow_html=True,
        )
    if comparison["missing"]:
        st.markdown("**Missing from supplied evidence**")
        st.markdown(
            "".join(
                f'<span class="resume-gap">{html.escape(value)}</span>'
                for value in comparison["missing"]
            ),
            unsafe_allow_html=True,
        )
    if comparison["omitted"]:
        st.markdown("**Supported by evidence but omitted from suggested text**")
        st.markdown(
            "".join(
                f'<span class="resume-omitted">{html.escape(value)}</span>'
                for value in comparison["omitted"]
            ),
            unsafe_allow_html=True,
        )


st.title("ATS Resume Maker")
st.caption("Create a truthful, job-specific resume from your existing experience.")
st.warning(
    "No system can guarantee a score from every external ATS. The displayed score is "
    "a transparent local readiness rubric, with a 98/100 target—not a hiring guarantee."
)
st.info(
    "Privacy: your extracted resume and job description are sent only to the provider "
    "you configure, and only after you press Generate. Files remain in this session."
)

upload = st.file_uploader(
    "Upload your current resume",
    type=("pdf", "docx", "txt"),
    help="Maximum 5 MB. PDFs must contain searchable text; scanned PDFs need OCR first.",
)
if upload is not None:
    content = upload.getvalue()
    digest = hashlib.sha256(content).hexdigest()
    if digest != st.session_state.get("resume_source_digest"):
        try:
            extracted = extract_resume(upload.name, content)
            st.session_state["resume_source_digest"] = digest
            st.session_state["resume_source_filename"] = extracted.filename
            st.session_state["resume_source_text"] = extracted.text
            clear_generated_resume()
        except ResumeExtractionError as error:
            st.error(str(error))

source_text = st.session_state.get("resume_source_text", "")
if source_text:
    filename = st.session_state.get("resume_source_filename", "uploaded resume")
    st.success(f"Using {filename}: {len(source_text):,} extracted characters")
    with st.expander("Review extracted resume text"):
        st.text(source_text)

job_description = st.text_area(
    "Job description",
    height=260,
    max_chars=60_000,
    placeholder="Paste the complete job description here…",
    key=restore_widget("job_description", ""),
    on_change=store_widget,
    args=("job_description",),
)
target_job_title = st.text_input(
    "Target job title (optional)",
    placeholder="e.g. Frontend Developer",
    help="Use this when the advert does not contain an explicit job title.",
    key=restore_widget("target_job_title", ""),
    on_change=store_widget,
    args=("target_job_title",),
)
if job_description.strip() and not target_job_title.strip():
    st.info(
        "No target title was supplied. If the advert has no explicit title, the model "
        "will infer one and label it for review. Enter the advertised title here when known."
    )
verified_achievements = st.text_area(
    "Verified achievements (optional)",
    height=120,
    max_chars=10_000,
    placeholder=(
        "Add only facts you can verify, one per line, such as: "
        "Reduced deployment time by 25%."
    ),
    help="These notes become source evidence. Do not enter estimated or invented metrics.",
    key=restore_widget("verified_achievements", ""),
    on_change=store_widget,
    args=("verified_achievements",),
)

st.subheader("Language-model provider")
provider_col, model_col = st.columns(2)
with provider_col:
    base_url = st.text_input(
        "OpenAI-compatible base URL",
        help="Defaults to the Z.AI Coding endpoint; replace it for another provider.",
        key=restore_widget(
            "provider_base_url", "https://api.z.ai/api/coding/paas/v4"
        ),
        on_change=store_widget,
        args=("provider_base_url",),
    )
with model_col:
    model = st.text_input(
        "Model",
        placeholder="Provider model ID",
        key=restore_widget("provider_model", "glm-5.1"),
        on_change=store_widget,
        args=("provider_model",),
    )
api_key = st.text_input(
    "API key",
    type="password",
    help="Held only in this Streamlit session and sent only to the configured provider.",
    key=restore_widget("provider_api_key", ""),
    on_change=store_widget,
    args=("provider_api_key",),
)
timeout = st.number_input(
    "Generation timeout (seconds)",
    min_value=30,
    max_value=300,
    step=30,
    help="GLM reasoning requests can take several minutes for long resumes.",
    key=restore_widget("provider_timeout", 180),
    on_change=store_widget,
    args=("provider_timeout",),
)
json_mode = st.checkbox(
    "Use JSON response mode",
    help="Disable this if your OpenAI-compatible provider does not support response_format.",
    key=restore_widget("provider_json_mode", True),
    on_change=store_widget,
    args=("provider_json_mode",),
)
consent = st.checkbox(
    "I understand my resume and job description will be sent to this provider",
    key=restore_widget("provider_consent", False),
    on_change=store_widget,
    args=("provider_consent",),
)

ready = all(
    (
        source_text,
        len(job_description.strip()) >= 20,
        base_url.strip(),
        model.strip(),
        api_key.strip(),
        consent,
    )
)
generate = st.button("Generate tailored resume", type="primary", disabled=not ready)

if generate:
    clear_generated_resume()
    try:
        config = OpenAICompatibleConfig(
            base_url=base_url,
            api_key=api_key,
            model=model,
            json_mode=json_mode,
            timeout=int(timeout),
        )
        with st.spinner("Tailoring and validating resume…"):
            package = generate_resume_package(
                OpenAICompatibleClient(config),
                source_resume=source_text,
                job_description=job_description,
                requested_target_role=target_job_title,
                verified_achievements=verified_achievements,
            )
            assessment = package.assessment
        st.session_state["resume_generated_data"] = assessment.data
        st.session_state["resume_generated_docx"] = package.docx_content
        st.session_state["resume_generated_pdf"] = package.pdf_content
        st.session_state["resume_generated_score"] = assessment.score
        st.session_state["resume_generated_breakdown"] = assessment.breakdown
        st.session_state["resume_generated_warnings"] = assessment.warnings
        st.session_state["resume_generated_missing"] = assessment.missing_requirements
    except ResumeValidationError as error:
        if error.generated_data is not None:
            st.session_state["resume_rejected_output"] = getattr(
                error, "raw_generated_data", error.generated_data
            )
        if error.renderable and hasattr(error, "docx_content"):
            st.session_state["resume_draft_data"] = error.generated_data
            st.session_state["resume_draft_docx"] = error.docx_content
            st.session_state["resume_draft_pdf"] = error.pdf_content
            st.session_state["resume_draft_error"] = str(error)
        st.error(str(error))
    except (OpenAICompatibleError, ResumeDocumentError) as error:
        st.error(str(error))

generated_data = st.session_state.get("resume_generated_data")
rejected_output = st.session_state.get("resume_rejected_output")
draft_data = st.session_state.get("resume_draft_data")
if draft_data is not None:
    st.divider()
    st.subheader("Unvalidated resume draft")
    st.warning(
        "Grounding validation failed. This preview and its downloads may contain "
        "invented or unsupported claims. Review and correct every statement before use."
    )
    if st.session_state.get("resume_draft_error"):
        st.error(st.session_state["resume_draft_error"])
    st.text_area(
        "Unvalidated resume preview",
        value=resume_plain_text(draft_data),
        height=420,
        disabled=True,
    )
    render_resume_comparison(source_text, draft_data, verified_achievements)
    render_pdf_preview(st.session_state["resume_draft_pdf"])
    render_ats_review(draft_data, job_description)
    with st.expander("Review raw rejected model JSON"):
        st.code(
            json.dumps(rejected_output, ensure_ascii=False, indent=2),
            language="json",
        )
    stem = safe_download_stem(draft_data.get("contact", {}).get("name"))
    draft_docx, draft_pdf = st.columns(2)
    with draft_docx:
        st.download_button(
            "Download unvalidated DOCX",
            data=st.session_state["resume_draft_docx"],
            file_name=f"{stem}-unvalidated-resume.docx",
            mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )
    with draft_pdf:
        st.download_button(
            "Download unvalidated PDF",
            data=st.session_state["resume_draft_pdf"],
            file_name=f"{stem}-unvalidated-resume.pdf",
            mime="application/pdf",
        )
elif rejected_output is not None:
    st.divider()
    st.subheader("Rejected model output")
    st.warning(
        "The model response has an invalid schema and cannot be converted into resume "
        "documents. Review the raw JSON below."
    )
    st.code(json.dumps(rejected_output, ensure_ascii=False, indent=2), language="json")

if generated_data:
    st.divider()
    st.subheader("Generated resume")
    score_col, status_col = st.columns(2)
    score = st.session_state["resume_generated_score"]
    score_col.metric("ATS readiness (local rubric)", f"{score}/100")
    status_col.metric("98/100 target", "Met" if score >= 98 else "Not met")
    st.progress(score / 100)

    breakdown = st.session_state.get("resume_generated_breakdown", {})
    st.dataframe(
        pd.DataFrame(
            [{"Criterion": key.replace("_", " ").title(), "Points": value} for key, value in breakdown.items()]
        ),
        hide_index=True,
        width="stretch",
    )

    missing = st.session_state.get("resume_generated_missing", ())
    if missing:
        st.warning("Unsupported or missing job requirements: " + "; ".join(missing))
    for warning in st.session_state.get("resume_generated_warnings", ()):
        st.warning(warning)

    st.text_area(
        "Generated resume preview",
        value=resume_plain_text(generated_data),
        height=420,
        disabled=True,
    )
    render_resume_comparison(source_text, generated_data, verified_achievements)
    render_pdf_preview(st.session_state["resume_generated_pdf"])
    render_ats_review(generated_data, job_description)
    st.warning(
        "Review every statement before applying. The app blocks unsupported evidence and "
        "new numeric claims, but human review remains required."
    )
    stem = safe_download_stem(generated_data.get("contact", {}).get("name"))
    download_docx, download_pdf = st.columns(2)
    with download_docx:
        st.download_button(
            "Download DOCX",
            data=st.session_state["resume_generated_docx"],
            file_name=f"{stem}-tailored-resume.docx",
            mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )
    with download_pdf:
        st.download_button(
            "Download PDF",
            data=st.session_state["resume_generated_pdf"],
            file_name=f"{stem}-tailored-resume.pdf",
            mime="application/pdf",
        )

with st.expander("How the local ATS-readiness score works"):
    st.markdown(
        """
The 100-point rubric measures parseable structure, contact details, grounded source
evidence, job-keyword coverage, standard section content and action-led bullet quality.
It does not reproduce any commercial ATS algorithm. A lower score is preferable to
inventing unsupported experience or keyword-stuffing.
"""
    )

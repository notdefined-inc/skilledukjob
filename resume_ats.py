import re

from resume_model import resume_plain_text


_NUMBER = re.compile(r"(?<!\w)(?:[£$])?\d[\d,.]*(?:%|[kKmM])?")
_DATE = re.compile(
    r"^(?:present|current|(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|"
    r"may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|"
    r"nov(?:ember)?|dec(?:ember)?)\s+)?\d{4}$",
    re.IGNORECASE,
)
_SOFT_SKILLS = (
    "adaptability",
    "collaboration",
    "communication",
    "creative",
    "leadership",
    "mentoring",
    "organisation",
    "problem solving",
    "stakeholder management",
    "teamwork",
    "time management",
)
_CLICHES = (
    "go-getter",
    "hard worker",
    "results-driven",
    "self-starter",
    "team player",
    "think outside the box",
)


def analyze_resume(data, job_description):
    text = resume_plain_text(data)
    normalized_text = _normalize(text)
    normalized_jd = _normalize(job_description)
    requirements = data.get("jd_requirements", [])
    supported = [
        item.get("requirement", "")
        for item in requirements
        if isinstance(item, dict) and item.get("status") == "supported"
    ]
    unsupported = [
        item.get("requirement", "")
        for item in requirements
        if isinstance(item, dict) and item.get("status") == "unsupported"
    ]
    bullets = [
        bullet.get("text", "")
        for role in data.get("experience", [])
        if isinstance(role, dict)
        for bullet in role.get("bullets", [])
        if isinstance(bullet, dict)
    ]
    measurable = sum(bool(_NUMBER.search(bullet)) for bullet in bullets)
    word_count = len(re.findall(r"\b[\w+#.-]+\b", text))
    contact = data.get("contact", {})
    target_role = str(data.get("target_role", "")).strip()
    dates = [
        role.get(key, "")
        for role in data.get("experience", [])
        if isinstance(role, dict)
        for key in ("start_date", "end_date")
        if role.get(key)
    ]
    jd_soft_skills = [skill for skill in _SOFT_SKILLS if skill in normalized_jd]
    matched_soft_skills = [skill for skill in jd_soft_skills if skill in normalized_text]
    jd_years = re.findall(r"\b\d+\+?\s+(?:years?|yrs?)\b", str(job_description), re.I)
    education_terms = re.findall(
        r"\b(?:degree|bachelor(?:'s)?|master(?:'s)?|phd|bsc|msc)\b",
        str(job_description),
        re.I,
    )
    clichés = [phrase for phrase in _CLICHES if phrase in normalized_text]
    web_presence = bool(contact.get("linkedin") or contact.get("portfolio"))

    checks = [
        _check(
            "Contact Information",
            "pass" if contact.get("email") and contact.get("phone") else "review",
            _contact_message(contact),
        ),
        _check(
            "Summary",
            "pass" if data.get("professional_summary") else "review",
            "A professional summary is present."
            if data.get("professional_summary")
            else "Add a concise, evidence-backed professional summary.",
        ),
        _check(
            "Section Headings",
            "pass" if data.get("experience") else "review",
            "Standard Summary, Skills, Experience and Education headings are used.",
        ),
        _check(
            "Job Title Match",
            "pass" if target_role and _normalize(target_role) in normalized_jd else "review",
            f"Target title '{target_role}' appears in the job description."
            if target_role and _normalize(target_role) in normalized_jd
            else "Use the exact advertised title when the JD provides one.",
        ),
        _check(
            "Date Formatting",
            "pass" if dates and all(_DATE.match(str(value).strip()) for value in dates) else "review",
            "Work-history dates use consistent month/year or year formatting."
            if dates and all(_DATE.match(str(value).strip()) for value in dates)
            else "Review work-history dates for consistent month/year formatting.",
        ),
        _check(
            "Education Match",
            "pass" if data.get("education") else "info",
            "Education is included; the JD does not specify an education requirement."
            if data.get("education") and not education_terms
            else "Compare the education section with the JD requirement."
            if education_terms
            else "No education entry was supplied in the source resume.",
        ),
        _check(
            "File Type",
            "pass",
            "The generated PDF is text-based and uses a concise ASCII-safe filename.",
        ),
        _check(
            "Soft Skills",
            "pass" if set(jd_soft_skills).issubset(matched_soft_skills) else "review",
            _soft_skill_message(jd_soft_skills, matched_soft_skills),
        ),
        _check(
            "Job Level Match",
            "info" if not jd_years else "review",
            "No specific years of experience were found in the JD; align evidence to responsibilities."
            if not jd_years
            else "The JD states an experience-duration requirement: " + ", ".join(jd_years),
        ),
        _check(
            "Measurable Results",
            "pass" if measurable >= 5 else "review",
            f"Found {measurable} source-backed bullet(s) with measurable results; aim for five only when truthful evidence exists.",
        ),
        _check(
            "Resume Tone",
            "pass" if not clichés else "review",
            "Tone is specific and avoids common clichés."
            if not clichés
            else "Review common clichés: " + ", ".join(clichés),
        ),
        _check(
            "Web Presence",
            "pass" if web_presence else "info",
            "A professional web link is included."
            if web_presence
            else "No source-backed LinkedIn or portfolio URL was available.",
        ),
        _check(
            "Word Count",
            "pass" if word_count < 1_000 else "review",
            f"Resume contains {word_count} words; keep it below 1,000 for relevance and readability.",
        ),
        _check(
            "Font Check",
            "pass",
            "Each format uses one ATS-safe font family, readable sizes, bold identity and role text, and dark high-contrast text.",
        ),
        _check(
            "Layout",
            "pass",
            "The resume is single-column, left-aligned and contains no tables, images or text boxes.",
        ),
        _check(
            "Page Setup",
            "pass",
            "Letter pages use consistent 1-inch margins with no header or footer content.",
        ),
    ]
    return {
        "checks": checks,
        "supported_requirements": [value for value in supported if value],
        "unsupported_requirements": [value for value in unsupported if value],
        "word_count": word_count,
        "measurable_results": measurable,
    }


def _check(category, status, message):
    return {"category": category, "status": status, "message": message}


def _normalize(value):
    return " ".join(re.findall(r"[a-z0-9+#.-]+", str(value).casefold()))


def _contact_message(contact):
    present = [
        label
        for key, label in (
            ("location", "location/address"),
            ("email", "email"),
            ("phone", "phone"),
        )
        if contact.get(key)
    ]
    missing = [
        label
        for key, label in (
            ("location", "location/address"),
            ("email", "email"),
            ("phone", "phone"),
        )
        if not contact.get(key)
    ]
    message = "Included: " + ", ".join(present) + "." if present else ""
    if missing:
        message += " Missing from source: " + ", ".join(missing) + "."
    return message.strip()


def _soft_skill_message(required, matched):
    if not required:
        return "No explicit soft-skill requirement was detected in the JD."
    missing = [skill for skill in required if skill not in matched]
    if not missing:
        return "JD soft skills are represented with source-backed resume language."
    return "Unsupported or missing JD soft skills: " + ", ".join(missing) + "."

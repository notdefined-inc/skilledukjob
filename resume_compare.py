import html
import re


def build_resume_comparison(source_text, suggested_text, requirements):
    matched = []
    omitted = []
    missing = []
    for item in requirements or []:
        if not isinstance(item, dict):
            continue
        requirement = str(item.get("requirement", "")).strip()
        if not requirement:
            continue
        if item.get("status") == "supported":
            if _phrase_pattern(requirement).search(str(suggested_text or "")):
                matched.append(requirement)
            else:
                omitted.append(requirement)
        elif item.get("status") == "unsupported":
            missing.append(requirement)
    return {
        "source_html": highlight_phrases(source_text, matched),
        "suggested_html": highlight_phrases(suggested_text, matched),
        "matched": _unique(matched),
        "omitted": _unique(omitted),
        "missing": _unique(missing),
    }


def highlight_phrases(text, phrases):
    value = str(text or "")
    candidates = []
    for phrase in sorted(_unique(phrases), key=len, reverse=True):
        for match in _phrase_pattern(phrase).finditer(value):
            candidates.append((match.start(), match.end()))
    selected = []
    for start, end in sorted(candidates, key=lambda span: (-(span[1] - span[0]), span[0])):
        if not any(start < used_end and end > used_start for used_start, used_end in selected):
            selected.append((start, end))
    parts = []
    cursor = 0
    for start, end in sorted(selected):
        parts.append(html.escape(value[cursor:start]))
        parts.append(
            '<mark class="resume-match">'
            + html.escape(value[start:end])
            + "</mark>"
        )
        cursor = end
    parts.append(html.escape(value[cursor:]))
    return "".join(parts)


def _phrase_pattern(phrase):
    tokens = re.findall(r"[a-z0-9+#]+", str(phrase).casefold())
    if not tokens:
        return re.compile(r"(?!x)x")
    body = r"[^a-z0-9+#]*".join(re.escape(token) for token in tokens)
    return re.compile(rf"(?<![a-z0-9]){body}(?![a-z0-9])", re.IGNORECASE)


def _unique(values):
    result = []
    seen = set()
    for value in values:
        key = str(value).casefold()
        if key not in seen:
            seen.add(key)
            result.append(value)
    return result

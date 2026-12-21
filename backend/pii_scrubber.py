"""Local PII masking. Runs entirely in-process before any payload leaves toward Langflow."""
import copy
import re

# Fields containing structured PII values and their token type names.
_FIELD_TOKENS = {
    "patient_name": "NAME",
    "nik": "NIK",
    "bpjs_number": "BPJS",
    "medical_record_no": "MRN",
    "phone": "PHONE",
    "address": "ADDRESS",
}

# Regex patterns applied to free-text resume notes.
_TEXT_PATTERNS = [
    # 16-digit NIK (optionally space/dash separated in groups of 4)
    (re.compile(r"\b(\d{4}[-\s]?\d{4}[-\s]?\d{4}[-\s]?\d{4})\b"), "NIK"),
    # 13-digit BPJS number
    (re.compile(r"\b(\d{13})\b"), "BPJS"),
    # Indonesian mobile numbers: +62 or 08 prefix
    (re.compile(r"(\+62\s?\d{3,4}[-\s]?\d{3,4}[-\s]?\d{3,4}|08\d{2}[-\s]?\d{3,4}[-\s]?\d{3,5})"), "PHONE"),
    # Medical record numbers, e.g. RM-001001 or RM 001001 or RM/001001
    (re.compile(r"\bRM[-/\s]?[A-Z0-9-]{3,}\b", re.IGNORECASE), "MRN"),
]


def scrub(payload: dict, resume_text: str | None = None) -> dict:
    """Return masked payload copy, masked resume text, field count, and types masked.

    Privacy boundary: no original PII values are stored in the returned structure.
    Exact payload field values (name, NIK, address, etc.) are also replaced inside
    the resume_text so that verbatim copies in clinical notes are masked.
    """
    masked_payload = copy.deepcopy(payload)
    counters: dict[str, int] = {}
    types_masked: list[str] = []

    # Collect original values before masking so we can find them in resume_text.
    original_values: list[tuple[str, str]] = []

    for field, token_type in _FIELD_TOKENS.items():
        value = masked_payload.get(field)
        if value and str(value).strip():
            idx = counters.get(token_type, 0) + 1
            counters[token_type] = idx
            token = f"[{token_type}_{idx}]"
            original_values.append((str(value).strip(), token))
            masked_payload[field] = token
            if token_type not in types_masked:
                types_masked.append(token_type)

    masked_text: str | None = None
    if resume_text:
        # First replace verbatim field values (case-insensitive) from the payload.
        text = resume_text
        for original, token in original_values:
            if original:
                text = re.sub(re.escape(original), token, text, flags=re.IGNORECASE)
        # Then apply the structural regex patterns.
        masked_text = _scrub_text(text, counters)

    total = sum(counters.values())

    return {
        "masked_payload": masked_payload,
        "masked_text": masked_text,
        "pii_scrubbed_count": total,
        "pii_types_masked": types_masked,
    }


def _scrub_text(text: str, counters: dict) -> str:
    """Replace PII patterns in free text with indexed tokens."""
    result = text
    for pattern, token_type in _TEXT_PATTERNS:
        def _replace(m: re.Match, tt: str = token_type) -> str:
            idx = counters.get(tt, 0) + 1
            counters[tt] = idx
            return f"[{tt}_{idx}]"
        result = pattern.sub(_replace, result)
    return result


def scrub_text_only(text: str) -> dict:
    """Scrub PII from a plain text string without a claim payload."""
    counters: dict[str, int] = {}
    masked = _scrub_text(text, counters)
    total = sum(counters.values())
    types_masked = list({t for _, t in _TEXT_PATTERNS if counters.get(t, 0) > 0})
    return {
        "masked_text": masked,
        "pii_scrubbed_count": total,
        "pii_types_masked": types_masked,
    }

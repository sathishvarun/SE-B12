"""Mask personal numbers before any text is sent to the AI model."""
import re

PATTERNS = [
    ("[AADHAAR]", re.compile(r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b")),
    ("[EMAIL]", re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")),
    ("[PHONE]", re.compile(r"(?:\+?91[\s-]?)?\b[6-9]\d{4}[\s-]?\d{5}\b")),
]


def redact(text: str) -> tuple[str, int]:
    count = 0
    for label, pat in PATTERNS:
        text, n = pat.subn(label, text)
        count += n
    return text, count

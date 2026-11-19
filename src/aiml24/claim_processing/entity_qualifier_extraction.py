"""M2-C2 literal source-span extraction; it never infers missing facts."""

from __future__ import annotations

import re
from dataclasses import dataclass

from aiml24.contracts.models import RawInput


@dataclass(frozen=True)
class ClaimFieldSpan:
    field: str
    text: str
    start_char: int
    end_char: int


@dataclass(frozen=True)
class EntityQualifierExtractionResult:
    input_id: str
    raw_statement: str
    fields: tuple[ClaimFieldSpan, ...]


_PATTERNS = (
    ("actor", re.compile(r"Karnataka government|ಕರ್ನಾಟಕ ಸರ್ಕಾರವು|कर्नाटक सरकार", re.IGNORECASE)),
    ("year", re.compile(r"(?<![0-9])\d{4}(?![0-9])")),
    ("population", re.compile(r"all students|ಎಲ್ಲಾ ವಿದ್ಯಾರ್ಥಿಗಳಿಗೆ|सभी छात्रों को", re.IGNORECASE)),
    ("amount", re.compile(r"₹\s?\d+(?:,\d{3})*(?:\.\d+)?")),
    ("negation", re.compile(r"\bnot\b|ನೀಡುವುದಿಲ್ಲ|ಇಲ್ಲ|नहीं", re.IGNORECASE)),
)


def extract_literal_fields(raw: RawInput) -> EntityQualifierExtractionResult:
    """Return configured literal matches tied to exact raw-text offsets."""

    fields = sorted(
        (
            ClaimFieldSpan(
                field=field, text=match.group(), start_char=match.start(), end_char=match.end()
            )
            for field, pattern in _PATTERNS
            for match in pattern.finditer(raw.text)
        ),
        key=lambda span: span.start_char,
    )
    return EntityQualifierExtractionResult(
        input_id=str(raw.input_id), raw_statement=raw.text, fields=tuple(fields)
    )

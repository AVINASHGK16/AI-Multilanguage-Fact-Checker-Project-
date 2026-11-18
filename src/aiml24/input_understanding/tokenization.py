"""Small deterministic tokenization candidates for the M2-A experiment.

The candidates deliberately report offsets against exactly one supplied coordinate text.  They do
not infer language, translate, or map offsets between raw and normalized representations.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from time import perf_counter_ns

from aiml24.contracts.models import RawInput


@dataclass(frozen=True)
class Token:
    """A token and a half-open character range into ``offset_text``."""

    text: str
    start_char: int
    end_char: int
    kind: str


@dataclass(frozen=True)
class TokenizationResult:
    """An experimental candidate's result for one unmodified coordinate text."""

    candidate: str
    input_id: str
    offset_text: str
    tokens: tuple[Token, ...]
    punctuation_policy: str
    elapsed_ns: int


# The Indic blocks retain combining signs which Python's ``\w`` does not consistently group with
# their base letter. Numbers and date/currency shapes are matched before generic word text.
_STRUCTURED_TOKEN = re.compile(
    r"(?P<date>\d{1,4}[/-]\d{1,2}[/-]\d{1,4})"
    r"|(?P<currency>[₹$€]\s?\d+(?:[,.]\d+)*)"
    r"|(?P<number>\d+(?:[,.]\d+)*)"
    r"|(?P<word>[\w\u0300-\u036F\u0C80-\u0CFF\u0900-\u0963\u0966-\u097F]+(?:['’-][\w\u0300-\u036F\u0C80-\u0CFF\u0900-\u0963\u0966-\u097F]+)*)"
    r"|(?P<punct>[^\s])"
)


def tokenize_candidate_a(raw: RawInput, offset_text: str) -> TokenizationResult:
    """Whitespace-only baseline: transparent, but punctuation remains attached to text."""

    started = perf_counter_ns()
    tokens = tuple(
        Token(text=match.group(), start_char=match.start(), end_char=match.end(), kind="text")
        for match in re.finditer(r"\S+", offset_text)
    )
    return TokenizationResult(
        candidate="A",
        input_id=str(raw.input_id),
        offset_text=offset_text,
        tokens=tokens,
        punctuation_policy="Punctuation remains attached to its non-whitespace token.",
        elapsed_ns=perf_counter_ns() - started,
    )


def tokenize_candidate_b(raw: RawInput, offset_text: str) -> TokenizationResult:
    """Unicode-aware pattern baseline separating punctuation and preserving number-like forms."""

    started = perf_counter_ns()
    tokens = tuple(
        Token(
            text=match.group(),
            start_char=match.start(),
            end_char=match.end(),
            kind=next(name for name, value in match.groupdict().items() if value is not None),
        )
        for match in _STRUCTURED_TOKEN.finditer(offset_text)
    )
    return TokenizationResult(
        candidate="B",
        input_id=str(raw.input_id),
        offset_text=offset_text,
        tokens=tokens,
        punctuation_policy=("Punctuation is standalone; dates, currency, and numbers stay intact."),
        elapsed_ns=perf_counter_ns() - started,
    )

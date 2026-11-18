"""Deterministic M2-B checkability experiments; they never determine truth."""

from __future__ import annotations

from dataclasses import dataclass
from time import perf_counter_ns

from aiml24.contracts.models import ClaimCheckability, RawInput


@dataclass(frozen=True)
class ClaimDetectionResult:
    input_id: str
    candidate: str
    classification: ClaimCheckability
    rationale: str
    elapsed_ns: int


_REQUEST_PREFIXES = ("please", "check ", "kindly", "ದಯವಿಟ್ಟು", "कृपया")
_SUBJECTIVE_CUES = ("i think", "beautiful", "i feel", "ನನಗೆ", "ಸುಂದರ", "मुझे", "सुंदर")
_FACTUAL_CUES = (
    "government",
    "scheme",
    "launched",
    "announced",
    "karnataka",
    "ಸರ್ಕಾರ",
    "ಯೋಜನೆ",
    "ಪ್ರಾರಂಭ",
    "सरकार",
    "योजना",
    "शुरू",
)


def detect_candidate_a(raw: RawInput) -> ClaimDetectionResult:
    """Conservative syntax-only baseline: avoids guessing assertion checkability."""

    started = perf_counter_ns()
    if raw.text.rstrip().endswith("?"):
        classification = ClaimCheckability.UNCERTAIN
        rationale = "Question syntax alone does not establish a checkable proposition."
    else:
        classification = ClaimCheckability.UNCERTAIN
        rationale = "No language-specific or factual cue policy is applied by Candidate A."
    return ClaimDetectionResult(
        input_id=str(raw.input_id),
        candidate="A",
        classification=classification,
        rationale=rationale,
        elapsed_ns=perf_counter_ns() - started,
    )


def detect_candidate_b(raw: RawInput) -> ClaimDetectionResult:
    """Cue-based baseline for experiment comparison, not a general classifier."""

    started = perf_counter_ns()
    text = raw.text.casefold().strip()
    if text.startswith(_REQUEST_PREFIXES):
        classification = ClaimCheckability.REQUEST_NEEDS_CONTEXT
        rationale = "Request cue found; no proposition is extracted from the request alone."
    elif any(cue in text for cue in _SUBJECTIVE_CUES):
        classification = ClaimCheckability.SUBJECTIVE_OPINION
        rationale = "Subjective or evaluative cue found; this is not treated as a factual claim."
    elif text.endswith("?") and any(cue in text for cue in _FACTUAL_CUES):
        classification = ClaimCheckability.CHECKABLE_QUESTION
        rationale = (
            "Question contains a configured factual cue and may express a verifiable proposition."
        )
    elif any(cue in text for cue in _FACTUAL_CUES):
        classification = ClaimCheckability.CHECKABLE_ASSERTION
        rationale = "Configured factual cue found; truth and evidence remain unassessed."
    else:
        classification = ClaimCheckability.UNCERTAIN
        rationale = "No configured request, subjective, or factual cue matched."
    return ClaimDetectionResult(
        input_id=str(raw.input_id),
        candidate="B",
        classification=classification,
        rationale=rationale,
        elapsed_ns=perf_counter_ns() - started,
    )

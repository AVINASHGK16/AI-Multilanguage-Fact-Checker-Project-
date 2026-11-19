"""Model-independent NLI adapter interface; no NLI model is installed in M4-E1."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol

from aiml24.contracts.models import LanguageCode


class NLIRelation(StrEnum):
    ENTAILMENT = "entailment"
    CONTRADICTION = "contradiction"
    NEUTRAL = "neutral"


class NLIInferenceStatus(StrEnum):
    COMPLETED = "completed"
    UNAVAILABLE = "unavailable"
    ERROR = "error"


@dataclass(frozen=True)
class NLIRequest:
    """Exact claim/passage input for an eventual multilingual NLI implementation."""

    original_claim: str
    exact_evidence_passage: str
    claim_language: LanguageCode = LanguageCode.UNKNOWN
    evidence_language: LanguageCode = LanguageCode.UNKNOWN


@dataclass(frozen=True)
class NLIResponse:
    """Model scores are model outputs, not calibrated probabilities."""

    relation: NLIRelation | None
    scores: dict[NLIRelation, float]
    model_identifier: str
    model_version: str | None
    status: NLIInferenceStatus
    error: str | None = None


class NLIAdapter(Protocol):
    """Stable boundary for a future model/library without importing it here."""

    def infer(self, request: NLIRequest) -> NLIResponse: ...


class UnavailableNLIAdapter:
    """Explicit non-model implementation used when no approved adapter is configured."""

    def __init__(self, reason: str = "No NLI adapter has been configured.") -> None:
        self._reason = reason

    def infer(self, request: NLIRequest) -> NLIResponse:
        # Deliberately do not inspect or classify request text.
        return NLIResponse(
            relation=None,
            scores={},
            model_identifier="unconfigured",
            model_version=None,
            status=NLIInferenceStatus.UNAVAILABLE,
            error=self._reason,
        )

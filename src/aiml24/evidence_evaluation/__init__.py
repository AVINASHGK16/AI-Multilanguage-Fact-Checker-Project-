"""Evidence provenance/readiness checks and a model-independent NLI boundary."""

from .assessment import (
    CandidatePassage,
    EvaluationReadiness,
    EvidenceAssessment,
    SourceProvenanceStatus,
    SourceRecord,
    assess_evidence,
)
from .nli import NLIAdapter, NLIRequest, NLIResponse, UnavailableNLIAdapter

__all__ = [
    "CandidatePassage",
    "EvidenceAssessment",
    "EvaluationReadiness",
    "NLIAdapter",
    "NLIRequest",
    "NLIResponse",
    "SourceProvenanceStatus",
    "SourceRecord",
    "UnavailableNLIAdapter",
    "assess_evidence",
]

"""Versioned contracts shared across AIML-24 modules."""

from .models import (
    CONTRACT_VERSION,
    ClaimIntakeAcknowledgement,
    ExtractedClaim,
    LanguageIdentificationResult,
    NormalizedInput,
    RawInput,
    RetrievedEvidence,
    VerificationResult,
)

__all__ = [
    "CONTRACT_VERSION",
    "ClaimIntakeAcknowledgement",
    "ExtractedClaim",
    "LanguageIdentificationResult",
    "NormalizedInput",
    "RawInput",
    "RetrievedEvidence",
    "VerificationResult",
]

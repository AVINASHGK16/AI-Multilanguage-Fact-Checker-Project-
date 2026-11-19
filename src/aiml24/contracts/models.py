"""Versioned data contracts; no NLP, retrieval, or verification logic lives here."""

from datetime import datetime
from enum import StrEnum
from typing import Annotated, Final, Literal
from uuid import UUID, uuid4

from pydantic import AnyHttpUrl, BaseModel, ConfigDict, Field

CONTRACT_VERSION: Final[Literal["1.0"]] = "1.0"

NonEmptyText = Annotated[str, Field(min_length=1)]


class LanguageCode(StrEnum):
    """Initial supported language codes plus an explicit unknown state."""

    KANNADA = "kn"
    HINDI = "hi"
    ENGLISH = "en"
    UNKNOWN = "und"


class ScriptCode(StrEnum):
    KANNADA = "Knda"
    DEVANAGARI = "Deva"
    LATIN = "Latn"
    MIXED = "Zyyy"
    UNKNOWN = "Zzzz"


class Verdict(StrEnum):
    SUPPORTED = "supported"
    REFUTED = "refuted"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"
    NOT_ASSESSABLE = "not_assessable"


class ClaimCheckability(StrEnum):
    """Whether text appears to contain a potentially evidence-checkable proposition."""

    CHECKABLE_ASSERTION = "checkable_assertion"
    CHECKABLE_QUESTION = "checkable_question"
    SUBJECTIVE_OPINION = "subjective_opinion"
    REQUEST_NEEDS_CONTEXT = "request_needs_context"
    UNCERTAIN = "uncertain"


class ClaimIntakeStatus(StrEnum):
    """Structural intake outcome; this does not assess truth or checkability."""

    ACCEPTED_FOR_LATER_PROCESSING = "accepted_for_later_processing"


class ContractModel(BaseModel):
    """Base model with intentionally strict, versioned interchange semantics."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=False)
    contract_version: Literal["1.0"] = CONTRACT_VERSION


class RawInput(ContractModel):
    """Unmodified user text. `text` must be persisted and passed through exactly as received."""

    input_id: UUID = Field(default_factory=uuid4)
    text: NonEmptyText
    received_at: datetime
    source_label: str | None = None


class NormalizedInput(ContractModel):
    """Derived normalization that preserves a reference to immutable raw input."""

    input_id: UUID
    raw_text: NonEmptyText
    normalized_text: NonEmptyText
    normalization_steps: list[str] = Field(default_factory=list)


class LanguageIdentificationResult(ContractModel):
    """Language and script assessment; confidence is a bounded estimate, not accuracy proof."""

    input_id: UUID
    primary_language: LanguageCode
    scripts: list[ScriptCode] = Field(min_length=1)
    confidence: float = Field(ge=0.0, le=1.0)
    is_code_mixed: bool = False
    secondary_languages: list[LanguageCode] = Field(default_factory=list)


class ClaimCheckabilityResult(ContractModel):
    """Experimental checkability assessment, explicitly separate from truth verification."""

    input_id: UUID
    classification: ClaimCheckability
    rationale: NonEmptyText
    candidate: NonEmptyText


class ClaimIntakeAcknowledgement(ContractModel):
    """Non-durable acknowledgment of a structurally valid explicit claim submission."""

    submission_id: UUID = Field(default_factory=uuid4)
    raw_statement: NonEmptyText
    received_at: datetime
    accepted: Literal[True] = True
    status: Literal[ClaimIntakeStatus.ACCEPTED_FOR_LATER_PROCESSING] = (
        ClaimIntakeStatus.ACCEPTED_FOR_LATER_PROCESSING
    )
    persistence: Literal["not_persisted"] = "not_persisted"


class ExtractedClaim(ContractModel):
    """A candidate factual claim; extraction does not determine truth."""

    claim_id: UUID = Field(default_factory=uuid4)
    input_id: UUID
    text: NonEmptyText
    language: LanguageCode
    start_char: int = Field(ge=0)
    end_char: int = Field(gt=0)
    extraction_confidence: float = Field(ge=0.0, le=1.0)


class RetrievedEvidence(ContractModel):
    """A source record with the excerpt actually used for later assessment."""

    evidence_id: UUID = Field(default_factory=uuid4)
    claim_id: UUID
    source_url: AnyHttpUrl
    publisher: NonEmptyText
    retrieved_at: datetime
    excerpt: NonEmptyText
    published_at: datetime | None = None
    language: LanguageCode = LanguageCode.UNKNOWN


class VerificationResult(ContractModel):
    """A verdict linked to evidence IDs; evidence-free verdicts are explicit abstentions."""

    claim_id: UUID
    verdict: Verdict
    rationale: NonEmptyText
    evidence_ids: list[UUID] = Field(default_factory=list)
    confidence: float = Field(ge=0.0, le=1.0)

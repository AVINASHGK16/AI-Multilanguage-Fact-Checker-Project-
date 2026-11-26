"""Processing-readiness checks for retrieved passages, not truth verification."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from pathlib import Path

from aiml24.contracts.models import LanguageCode


class SourceProvenanceStatus(StrEnum):
    """Admission state from the source-corpus boundary, never inferred from ranking."""

    ADMITTED_VERIFIED = "admitted_verified"
    PENDING_REVIEW = "pending_review"
    UNVERIFIED = "unverified"
    WITHDRAWN = "withdrawn"
    SYNTHETIC = "synthetic"


class PassageIntegrityStatus(StrEnum):
    VERIFIED = "verified"
    MISSING_REFERENCE = "missing_reference"
    ALTERED = "altered"
    EMPTY = "empty"


class TemporalStatus(StrEnum):
    KNOWN = "known"
    UNKNOWN = "unknown"
    AMBIGUOUS = "ambiguous"
    POTENTIALLY_OUTDATED = "potentially_outdated"


class RetrievalRelevanceStatus(StrEnum):
    """A lexical score is only a candidate-selection signal, never semantic relevance."""

    LEXICAL_CANDIDATE_ONLY = "lexical_candidate_only"
    HYBRID_CANDIDATE_ONLY = "hybrid_candidate_only"
    NO_RETRIEVAL_SIGNAL = "no_retrieval_signal"


class EvaluationReadiness(StrEnum):
    ELIGIBLE_FOR_FURTHER_EVALUATION = "eligible_for_further_evaluation"
    NEEDS_REVIEW = "needs_review"
    EXCLUDED = "excluded"


@dataclass(frozen=True)
class SourceRecord:
    """Provenance supplied by corpus admission.

    ``source_identifier`` remains a string so M3-E1's ``synthetic://`` identifiers
    are not forced through the HTTP-only ``RetrievedEvidence.source_url`` contract.
    """

    source_identifier: str
    publisher: str
    provenance_status: SourceProvenanceStatus
    recorded_excerpt: str | None
    published_at: datetime | None
    timezone_ambiguous: bool = False
    potentially_outdated: bool = False
    temporal_notice: str | None = None
    document_id: str | None = None
    title: str | None = None
    capture_ref: str | None = None
    capture_sha256: str | None = None
    parent_excerpt_id: str | None = None
    parent_excerpt_sha256: str | None = None
    manifest_path: Path | None = None
    capture_root: Path | None = None


@dataclass(frozen=True)
class CandidatePassage:
    """Exact retrieval text plus source-admission metadata."""

    passage_id: str
    excerpt: str
    source: SourceRecord
    retrieval_method: str
    retrieval_score: float | None
    language: LanguageCode = LanguageCode.UNKNOWN
    bm25_rank: int | None = None
    semantic_rank: int | None = None
    parent_passage_id: str | None = None
    start_char: int | None = None
    end_char: int | None = None
    excerpt_sha256: str | None = None


@dataclass(frozen=True)
class EvidenceAssessment:
    """Non-verdict assessment of one candidate passage for future NLI processing."""

    original_claim: str
    passage_id: str
    readiness: EvaluationReadiness
    provenance_status: SourceProvenanceStatus
    integrity_status: PassageIntegrityStatus
    temporal_status: TemporalStatus
    retrieval_relevance: RetrievalRelevanceStatus
    reasons: tuple[str, ...]
    provenance_verification: str = "unavailable"


def assess_evidence(original_claim: str, candidate: CandidatePassage) -> EvidenceAssessment:
    """Assess handoff safety without interpreting claim meaning."""

    integrity = _integrity_status(candidate.excerpt, candidate.source.recorded_excerpt)
    temporal = _temporal_status(candidate.source)
    relevance = _relevance_status(candidate.retrieval_score)
    if (
        candidate.retrieval_method == "hybrid_rrf"
        and relevance == RetrievalRelevanceStatus.LEXICAL_CANDIDATE_ONLY
    ):
        relevance = RetrievalRelevanceStatus.HYBRID_CANDIDATE_ONLY
    provenance_verification = "unavailable"
    reasons: list[str] = []
    if _is_synthetic_identifier(candidate.source.source_identifier):
        reasons.append("source identifier is explicitly synthetic and excluded")
    elif candidate.source.provenance_status == SourceProvenanceStatus.WITHDRAWN:
        reasons.append("source is withdrawn and excluded by source policy")
    elif candidate.source.provenance_status != SourceProvenanceStatus.ADMITTED_VERIFIED:
        reasons.append("source is not admitted and provenance-verified")
    else:
        from aiml24.evidence_evaluation.provenance import verify_provenance

        verified, provenance_reason = verify_provenance(candidate)
        provenance_verification = "verified" if verified else "failed"
        if not verified:
            reasons.append(provenance_reason)
    if integrity == PassageIntegrityStatus.EMPTY:
        reasons.append("retrieved excerpt is empty")
    elif integrity == PassageIntegrityStatus.ALTERED:
        reasons.append("retrieved excerpt does not match the source record")
    elif integrity == PassageIntegrityStatus.MISSING_REFERENCE:
        reasons.append("source record has no excerpt for integrity comparison")
    if temporal == TemporalStatus.UNKNOWN:
        reasons.append("publication date is unknown")
    elif temporal == TemporalStatus.AMBIGUOUS:
        reasons.append("publication time metadata is timezone-ambiguous")
    elif temporal == TemporalStatus.POTENTIALLY_OUTDATED:
        reasons.append("source record is marked potentially outdated")
    if relevance == RetrievalRelevanceStatus.HYBRID_CANDIDATE_ONLY:
        reasons.append(
            "hybrid ranking is a retrieval signal; semantic relevance remains unverified"
        )
    elif relevance == RetrievalRelevanceStatus.LEXICAL_CANDIDATE_ONLY:
        reasons.append("retrieval score is lexical only; semantic relevance remains unverified")
    else:
        reasons.append("retrieval returned no positive lexical signal")
    return EvidenceAssessment(
        original_claim=original_claim,
        passage_id=candidate.passage_id,
        readiness=(
            EvaluationReadiness.EXCLUDED
            if provenance_verification == "failed"
            else _readiness(candidate.source, integrity, temporal)
        ),
        provenance_status=candidate.source.provenance_status,
        integrity_status=integrity,
        temporal_status=temporal,
        retrieval_relevance=relevance,
        reasons=tuple(reasons),
        provenance_verification=provenance_verification,
    )


def _integrity_status(excerpt: str, recorded_excerpt: str | None) -> PassageIntegrityStatus:
    if not excerpt:
        return PassageIntegrityStatus.EMPTY
    if recorded_excerpt is None:
        return PassageIntegrityStatus.MISSING_REFERENCE
    if excerpt != recorded_excerpt:
        return PassageIntegrityStatus.ALTERED
    return PassageIntegrityStatus.VERIFIED


def _temporal_status(source: SourceRecord) -> TemporalStatus:
    if source.timezone_ambiguous:
        return TemporalStatus.AMBIGUOUS
    if source.published_at is not None and (
        source.published_at.tzinfo is None or source.published_at.utcoffset() is None
    ):
        return TemporalStatus.AMBIGUOUS
    if source.potentially_outdated:
        return TemporalStatus.POTENTIALLY_OUTDATED
    if source.published_at is None:
        return TemporalStatus.UNKNOWN
    return TemporalStatus.KNOWN


def _relevance_status(score: float | None) -> RetrievalRelevanceStatus:
    return (
        RetrievalRelevanceStatus.LEXICAL_CANDIDATE_ONLY
        if score is not None and score > 0
        else RetrievalRelevanceStatus.NO_RETRIEVAL_SIGNAL
    )


def _readiness(
    source: SourceRecord,
    integrity: PassageIntegrityStatus,
    temporal: TemporalStatus,
) -> EvaluationReadiness:
    if _is_synthetic_identifier(source.source_identifier):
        return EvaluationReadiness.EXCLUDED
    if source.provenance_status in {
        SourceProvenanceStatus.WITHDRAWN,
        SourceProvenanceStatus.SYNTHETIC,
    }:
        return EvaluationReadiness.EXCLUDED
    if integrity in {PassageIntegrityStatus.EMPTY, PassageIntegrityStatus.ALTERED}:
        return EvaluationReadiness.EXCLUDED
    if source.provenance_status != SourceProvenanceStatus.ADMITTED_VERIFIED:
        return EvaluationReadiness.NEEDS_REVIEW
    if integrity != PassageIntegrityStatus.VERIFIED or temporal != TemporalStatus.KNOWN:
        return EvaluationReadiness.NEEDS_REVIEW
    return EvaluationReadiness.ELIGIBLE_FOR_FURTHER_EVALUATION


def _is_synthetic_identifier(source_identifier: str) -> bool:
    return source_identifier.casefold().startswith("synthetic://")

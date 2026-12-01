"""Bounded synchronous processing; it never emits a factual verdict."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Literal, Protocol
from uuid import UUID

from aiml24.contracts.models import ClaimIntakeAcknowledgement, LanguageCode
from aiml24.evidence_evaluation.assessment import (
    CandidatePassage,
    EvaluationReadiness,
    EvidenceAssessment,
    SourceProvenanceStatus,
    SourceRecord,
    assess_evidence,
)
from aiml24.evidence_evaluation.nli import (
    NLIAdapter,
    NLIInferenceStatus,
    NLIRequest,
    NLIResponse,
    UnavailableNLIAdapter,
)
from aiml24.orchestration.relevance import RelevanceStatus, assess_relevance
from aiml24.retrieval.prototype import retrieve


class RetrievalMode(StrEnum):
    SYNTHETIC_EXPERIMENT = "synthetic_experiment"
    REAL_SOURCE = "real_source"


class ProcessingStatus(StrEnum):
    CORPUS_NOT_READY = "corpus_not_ready"
    PROVIDER_CONTRACT_ERROR = "provider_contract_error"
    SYNTHETIC_EXPERIMENT_COMPLETE = "synthetic_experiment_complete"
    EVIDENCE_NOT_ELIGIBLE = "evidence_not_eligible"
    NLI_UNAVAILABLE = "nli_unavailable"
    NLI_COMPLETED_NO_VERDICT = "nli_completed_no_verdict"
    RETRIEVAL_UNAVAILABLE = "retrieval_unavailable"
    INSUFFICIENT_RELEVANT_EVIDENCE = "insufficient_relevant_evidence"


@dataclass(frozen=True)
class RetrievalBatch:
    """Candidates plus provider-owned corpus readiness and provenance metadata."""

    mode: RetrievalMode
    corpus_id: str | None
    candidates: tuple[CandidatePassage, ...]
    corpus_ready: bool
    blocking_reasons: tuple[str, ...] = ()
    retrieval_unavailable: bool = False


class RetrievalProvider(Protocol):
    """A provider must preserve, rather than upgrade, corpus admission metadata."""

    mode: RetrievalMode

    def retrieve_candidates(self, original_claim: str) -> RetrievalBatch: ...


class SyntheticM3E1Provider:
    """Maps existing M3-E1 fixture hits to explicitly excluded candidates."""

    mode = RetrievalMode.SYNTHETIC_EXPERIMENT

    def retrieve_candidates(self, original_claim: str) -> RetrievalBatch:
        corpus_id, hits, _ = retrieve(original_claim, candidate="B", top_k=3)
        candidates = tuple(
            CandidatePassage(
                passage_id=hit.passage_id,
                excerpt=hit.excerpt,
                source=SourceRecord(
                    source_identifier=hit.url,
                    publisher=hit.publisher,
                    provenance_status=SourceProvenanceStatus.SYNTHETIC,
                    recorded_excerpt=hit.excerpt,
                    published_at=None,
                ),
                retrieval_method="BM25",
                retrieval_score=hit.score,
                language=_language_code(hit.language),
            )
            for hit in hits
        )
        return RetrievalBatch(
            mode=self.mode,
            corpus_id=corpus_id,
            candidates=candidates,
            corpus_ready=True,
            blocking_reasons=(
                "Synthetic experiment mode is not a real-source corpus and cannot verify evidence.",
            ),
        )


class NoAdmittedSourcesProvider:
    """Default real-source provider until M3-E2 independently admits a source."""

    mode = RetrievalMode.REAL_SOURCE

    def retrieve_candidates(self, original_claim: str) -> RetrievalBatch:
        return RetrievalBatch(
            mode=self.mode,
            corpus_id=None,
            candidates=(),
            corpus_ready=False,
            blocking_reasons=("No independently admitted real-source corpus is available.",),
        )


@dataclass(frozen=True)
class NLIInvocationSummary:
    passage_id: str
    status: NLIInferenceStatus
    relation: str | None
    model_identifier: str
    model_version: str | None
    error: str | None
    scores: dict[str, float]


@dataclass(frozen=True)
class ProcessingResult:
    original_claim: str
    submission_id: UUID
    persistence: Literal["not_persisted"]
    retrieval_mode: RetrievalMode
    processing_status: ProcessingStatus
    corpus_id: str | None
    retrieved_passages: tuple[CandidatePassage, ...]
    evidence_assessments: tuple[EvidenceAssessment, ...]
    nli_invocations: tuple[NLIInvocationSummary, ...]
    blocking_reasons: tuple[str, ...]
    relevance_decisions: tuple[tuple[str, RelevanceStatus], ...] = ()


class SynchronousClaimCoordinator:
    """Runs a bounded intake -> retrieval -> assessment -> optional NLI handoff."""

    def __init__(
        self,
        synthetic_provider: RetrievalProvider | None = None,
        real_source_provider: RetrievalProvider | None = None,
        nli_adapter: NLIAdapter | None = None,
    ) -> None:
        self._synthetic_provider = synthetic_provider or SyntheticM3E1Provider()
        self._real_source_provider = real_source_provider or NoAdmittedSourcesProvider()
        self._nli_adapter = nli_adapter or UnavailableNLIAdapter()

    def process(
        self,
        acknowledgement: ClaimIntakeAcknowledgement,
        mode: RetrievalMode,
        claim_language: LanguageCode = LanguageCode.UNKNOWN,
    ) -> ProcessingResult:
        provider = self._provider_for(mode)
        if provider.mode != mode:
            return self._provider_contract_error(
                acknowledgement,
                mode,
                f"Selected provider declares mode '{provider.mode}', not requested mode '{mode}'.",
            )
        batch = provider.retrieve_candidates(acknowledgement.raw_statement)
        if batch.mode != mode:
            return self._result(
                acknowledgement,
                batch,
                mode,
                ProcessingStatus.PROVIDER_CONTRACT_ERROR,
                (),
                (f"Provider returned batch mode '{batch.mode}', not requested mode '{mode}'.",),
            )
        if not batch.corpus_ready:
            return self._result(
                acknowledgement,
                batch,
                mode,
                ProcessingStatus.RETRIEVAL_UNAVAILABLE
                if batch.retrieval_unavailable
                else ProcessingStatus.CORPUS_NOT_READY,
                (),
                batch.blocking_reasons,
            )
        assessments = tuple(
            assess_evidence(acknowledgement.raw_statement, candidate)
            for candidate in batch.candidates
        )
        assessment_reasons = tuple(reason for item in assessments for reason in item.reasons)
        if mode == RetrievalMode.SYNTHETIC_EXPERIMENT:
            return self._result(
                acknowledgement,
                batch,
                mode,
                ProcessingStatus.SYNTHETIC_EXPERIMENT_COMPLETE,
                assessments,
                batch.blocking_reasons + assessment_reasons,
            )
        relevance_decisions = tuple(
            (
                candidate.passage_id,
                assess_relevance(
                    acknowledgement.raw_statement, candidate.excerpt, candidate.source.title
                ),
            )
            for candidate in batch.candidates
        )
        eligible = tuple(
            (candidate, assessment, decision)
            for candidate, assessment, (_, decision) in zip(
                batch.candidates, assessments, relevance_decisions, strict=True
            )
            if assessment.readiness == EvaluationReadiness.ELIGIBLE_FOR_FURTHER_EVALUATION
        )
        if not eligible:
            return self._result(
                acknowledgement,
                batch,
                mode,
                ProcessingStatus.EVIDENCE_NOT_ELIGIBLE,
                assessments,
                batch.blocking_reasons + assessment_reasons,
                relevance_decisions=relevance_decisions,
            )
        relevant = tuple(
            (candidate, assessment)
            for candidate, assessment, decision in eligible
            if decision == RelevanceStatus.RELEVANT_CANDIDATE
        )
        if not relevant:
            return self._result(
                acknowledgement,
                batch,
                mode,
                ProcessingStatus.INSUFFICIENT_RELEVANT_EVIDENCE,
                assessments,
                batch.blocking_reasons
                + assessment_reasons
                + ("No source passed the limited scheme relevance check.",),
                relevance_decisions=relevance_decisions,
            )
        invocations = tuple(
            _summary(
                candidate.passage_id,
                self._nli_adapter.infer(
                    NLIRequest(
                        original_claim=acknowledgement.raw_statement,
                        exact_evidence_passage=candidate.excerpt,
                        claim_language=claim_language,
                        evidence_language=candidate.language,
                    )
                ),
            )
            for candidate, _ in relevant
        )
        unavailable = any(item.status != NLIInferenceStatus.COMPLETED for item in invocations)
        return self._result(
            acknowledgement,
            batch,
            mode,
            ProcessingStatus.NLI_UNAVAILABLE
            if unavailable
            else ProcessingStatus.NLI_COMPLETED_NO_VERDICT,
            assessments,
            batch.blocking_reasons
            + assessment_reasons
            + tuple(item.error for item in invocations if item.error is not None),
            invocations,
            relevance_decisions,
        )

    def _provider_for(self, mode: RetrievalMode) -> RetrievalProvider:
        return (
            self._synthetic_provider
            if mode == RetrievalMode.SYNTHETIC_EXPERIMENT
            else self._real_source_provider
        )

    @staticmethod
    def _result(
        acknowledgement: ClaimIntakeAcknowledgement,
        batch: RetrievalBatch,
        requested_mode: RetrievalMode,
        status: ProcessingStatus,
        assessments: tuple[EvidenceAssessment, ...],
        reasons: tuple[str, ...],
        invocations: tuple[NLIInvocationSummary, ...] = (),
        relevance_decisions: tuple[tuple[str, RelevanceStatus], ...] = (),
    ) -> ProcessingResult:
        return ProcessingResult(
            original_claim=acknowledgement.raw_statement,
            submission_id=acknowledgement.submission_id,
            persistence=acknowledgement.persistence,
            retrieval_mode=requested_mode,
            processing_status=status,
            corpus_id=batch.corpus_id,
            retrieved_passages=batch.candidates,
            evidence_assessments=assessments,
            nli_invocations=invocations,
            blocking_reasons=reasons,
            relevance_decisions=relevance_decisions,
        )

    @staticmethod
    def _provider_contract_error(
        acknowledgement: ClaimIntakeAcknowledgement,
        requested_mode: RetrievalMode,
        reason: str,
    ) -> ProcessingResult:
        return ProcessingResult(
            original_claim=acknowledgement.raw_statement,
            submission_id=acknowledgement.submission_id,
            persistence=acknowledgement.persistence,
            retrieval_mode=requested_mode,
            processing_status=ProcessingStatus.PROVIDER_CONTRACT_ERROR,
            corpus_id=None,
            retrieved_passages=(),
            evidence_assessments=(),
            nli_invocations=(),
            blocking_reasons=(reason,),
        )


def _language_code(value: str) -> LanguageCode:
    try:
        return LanguageCode(value)
    except ValueError:
        return LanguageCode.UNKNOWN


def _summary(passage_id: str, response: NLIResponse) -> NLIInvocationSummary:
    return NLIInvocationSummary(
        passage_id=passage_id,
        status=response.status,
        relation=response.relation.value if response.relation is not None else None,
        model_identifier=response.model_identifier,
        model_version=response.model_version,
        error=response.error,
        scores={relation.value: score for relation, score in response.scores.items()},
    )

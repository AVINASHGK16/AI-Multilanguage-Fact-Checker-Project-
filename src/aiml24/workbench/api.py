"""FastAPI routes for the local M1 experiment workbench."""

from __future__ import annotations

import os
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from typing import Literal, cast
from uuid import UUID

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field, field_validator

from aiml24.claim_processing.intake import acknowledge_explicit_claim
from aiml24.contracts.models import LanguageCode, RawInput
from aiml24.evidence_evaluation.mdeberta_adapter import configured_mdeberta_adapter
from aiml24.evidence_evaluation.nli import NLIRequest, UnavailableNLIAdapter
from aiml24.input_understanding.fasttext_adapter import (
    FastTextLanguageIdentifier,
    ModelArtifactError,
)
from aiml24.input_understanding.language_identification import (
    ScriptSpan,
    detect_scripts_candidate_a,
)
from aiml24.input_understanding.normalization import normalize_candidate_a, normalize_candidate_b
from aiml24.input_understanding.tokenization import (
    TokenizationResult,
    tokenize_candidate_a,
    tokenize_candidate_b,
)
from aiml24.orchestration.synchronous import (
    ProcessingResult,
    ProcessingStatus,
    RetrievalMode,
    RetrievalProvider,
    SynchronousClaimCoordinator,
)
from aiml24.retrieval.hybrid_provider import PIBHybridProvider
from aiml24.retrieval.prototype import retrieve
from aiml24.retrieval.real_source import M3E2RealSourceProvider
from aiml24.retrieval.semantic import LocalE5Encoder
from aiml24.workbench.static import attach_frontend

MAX_INPUT_CHARS = 10_000
MAX_CLAIM_CHARS = 5_000
DEFAULT_MODEL_PATH = Path(".aiml24") / "models" / "lid.176.ftz"


class WorkbenchModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ExperimentRequest(WorkbenchModel):
    text: str = Field(min_length=1, max_length=MAX_INPUT_CHARS)


class NormalizeRequest(ExperimentRequest):
    candidate: Literal["A", "B"] = "A"
    language: LanguageCode = LanguageCode.UNKNOWN


class LanguageRequest(ExperimentRequest):
    experiment: Literal["script", "fasttext"] = "fasttext"
    top_k: int = Field(default=3, ge=1, le=10)


class TokenizeRequest(ExperimentRequest):
    candidate: Literal["A", "B"] = "B"


class ClaimIntakeRequest(WorkbenchModel):
    statement: str = Field(min_length=1, max_length=MAX_CLAIM_CHARS)

    @field_validator("statement")
    @classmethod
    def statement_must_contain_non_whitespace(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("statement must contain at least one non-whitespace character")
        return value


class ClaimProcessRequest(ClaimIntakeRequest):
    retrieval_mode: RetrievalMode = RetrievalMode.REAL_SOURCE


class NLISandboxRequest(WorkbenchModel):
    evidence_passage: str = Field(min_length=1, max_length=MAX_CLAIM_CHARS)
    claim: str = Field(min_length=1, max_length=MAX_CLAIM_CHARS)

    @field_validator("evidence_passage", "claim")
    @classmethod
    def sandbox_text_must_contain_non_whitespace(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("sandbox text must contain at least one non-whitespace character")
        return value


class EvidenceAssessmentResponse(WorkbenchModel):
    passage_id: str
    readiness: str
    provenance_status: str
    integrity_status: str
    temporal_status: str
    retrieval_relevance: str
    reasons: list[str]
    provenance_verification: str


class NLIInvocationResponse(WorkbenchModel):
    passage_id: str
    status: str
    relation: str | None
    model_identifier: str
    model_version: str | None
    error: str | None
    scores: dict[str, float]


class RetrievedPassageResponse(WorkbenchModel):
    passage_id: str
    excerpt: str
    source_url: str
    publisher: str
    language: str
    published_at: datetime | None
    retrieval_method: str
    retrieval_score: float | None
    temporal_notice: str | None
    bm25_rank: int | None
    semantic_rank: int | None
    parent_passage_id: str | None
    start_char: int | None
    end_char: int | None
    excerpt_sha256: str | None
    document_id: str | None
    title: str | None
    capture_ref: str | None
    capture_sha256: str | None
    parent_excerpt_id: str | None
    parent_excerpt_sha256: str | None
    coordinate_system: str | None
    admission_record_id: str | None


class ClaimProcessResponse(WorkbenchModel):
    original_claim: str
    submission_id: UUID
    persistence: Literal["not_persisted"]
    retrieval_mode: RetrievalMode
    processing_status: ProcessingStatus
    corpus_id: str | None
    retrieved_passages: list[RetrievedPassageResponse]
    evidence_assessments: list[EvidenceAssessmentResponse]
    nli_invocations: list[NLIInvocationResponse]
    relevance_decisions: list[dict[str, str]]
    blocking_reasons: list[str]


class NLISandboxResponse(WorkbenchModel):
    evidence_passage: str
    claim: str
    relation: str | None
    scores: dict[str, float]
    model_identifier: str
    model_version: str | None
    status: str
    error: str | None
    warning: str


class RetrieveRequest(ExperimentRequest):
    candidate: Literal["A", "B"] = "B"
    top_k: int = Field(default=3, ge=1, le=5)

    @field_validator("text")
    @classmethod
    def query_must_contain_non_whitespace(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("text must contain at least one non-whitespace character")
        return value


def create_app(
    model_path: Path | None = None,
    coordinator: SynchronousClaimCoordinator | None = None,
) -> FastAPI:
    """Create an app with a supplied test path or configured local model path."""

    configured_model_path = model_path or Path(
        os.getenv("AIML24_FASTTEXT_MODEL", str(DEFAULT_MODEL_PATH))
    )
    app = FastAPI(title="AIML-24 Experiment Workbench", version="0.1.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[os.getenv("AIML24_FRONTEND_ORIGIN", "http://localhost:5173")],
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )
    identifier = _identifier_for(configured_model_path)
    nli_adapter = configured_mdeberta_adapter(
        os.getenv("AIML24_M5_PROJECT"), os.getenv("AIML24_M5_CHECKPOINT")
    )
    sandbox_adapter = nli_adapter or UnavailableNLIAdapter()
    real_manifest = os.getenv("AIML24_M3_E2_CORPUS")
    capture_root = os.getenv("AIML24_M3_E2_CAPTURE_ROOT")
    real_provider: RetrievalProvider | None = (
        cast(
            RetrievalProvider,
            M3E2RealSourceProvider(
                Path(real_manifest), Path(capture_root) if capture_root else None
            ),
        )
        if real_manifest
        else None
    )
    e5_path = os.getenv("AIML24_E5_MODEL")
    if real_manifest and capture_root and e5_path:
        real_provider = PIBHybridProvider(
            Path(real_manifest), Path(capture_root), LocalE5Encoder(Path(e5_path))
        )
    claim_coordinator = coordinator or SynchronousClaimCoordinator(
        real_source_provider=real_provider, nli_adapter=nli_adapter
    )

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "service": "aiml24-experiment-workbench"}

    @app.post("/api/experiments/normalize")
    def normalize(request: NormalizeRequest) -> dict[str, object]:
        raw = _raw_input(request.text)
        result = (
            normalize_candidate_a(raw)
            if request.candidate == "A"
            else normalize_candidate_b(raw, request.language)
        )
        return {
            "experiment": f"normalization-{result.candidate.lower()}",
            "input_id": str(raw.input_id),
            "raw_text": raw.text,
            "processed_text": result.normalized.normalized_text,
            "supported": result.supported,
            "unsupported_reason": result.unsupported_reason,
            "latency_ns": result.elapsed_ns,
            "transformations": [
                {
                    "operation": record.operation,
                    "changed": record.changed,
                    "details": record.details,
                    "affected_character_count": record.affected_character_count,
                }
                for record in result.records
            ],
        }

    @app.post("/api/experiments/language")
    def language(request: LanguageRequest) -> dict[str, object]:
        raw = _raw_input(request.text)
        if request.experiment == "script":
            script_result = detect_scripts_candidate_a(raw)
            return {
                "experiment": "script",
                "input_id": str(raw.input_id),
                "raw_text": raw.text,
                "dominant_language": script_result.sentence_language.value
                if script_result.sentence_language
                else None,
                "scripts": _scripts(script_result.script_spans),
                "candidates": [],
                "uncertain": script_result.uncertain,
                "uncertainty_reasons": list(script_result.notes),
                "latency_ns": script_result.elapsed_ns,
            }
        try:
            fasttext_result = identifier.identify(raw, top_k=request.top_k)
        except ModelArtifactError as error:
            raise HTTPException(
                status_code=503,
                detail={
                    "code": "model_unavailable",
                    "message": str(error),
                    "model_path": str(configured_model_path),
                },
            ) from error
        return {
            "experiment": "fasttext",
            "input_id": fasttext_result.input_id,
            "raw_text": raw.text,
            "dominant_language": fasttext_result.dominant_language,
            "candidates": [
                {"language": candidate.language, "score": candidate.score}
                for candidate in fasttext_result.candidates
            ],
            "scripts": _scripts(fasttext_result.script_spans),
            "is_code_mixed": fasttext_result.is_code_mixed,
            "code_mixing_status": fasttext_result.code_mixing_status,
            "code_mixing_indicators": list(fasttext_result.code_mixing_indicators),
            "uncertain": fasttext_result.uncertain,
            "uncertainty_reasons": list(fasttext_result.uncertainty_reasons),
            "uncertainty_threshold": fasttext_result.uncertainty_threshold,
            "inference_representation": fasttext_result.inference_representation,
            "model_identifier": fasttext_result.model_identifier,
            "latency_ns": fasttext_result.inference_latency_ns,
        }

    @app.post("/api/experiments/tokenize")
    def tokenize(request: TokenizeRequest) -> dict[str, object]:
        raw = _raw_input(request.text)
        normalized = normalize_candidate_a(raw)
        tokenizer = tokenize_candidate_a if request.candidate == "A" else tokenize_candidate_b
        raw_result = tokenizer(raw, raw.text)
        normalized_result = tokenizer(raw, normalized.normalized.normalized_text)
        return {
            "experiment": f"tokenization-{request.candidate.lower()}",
            "input_id": str(raw.input_id),
            "raw_text": raw.text,
            "normalized_text": normalized.normalized.normalized_text,
            "raw_tokens": _tokens(raw_result),
            "normalized_tokens": _tokens(normalized_result),
            "raw_offset_text": raw_result.offset_text,
            "normalized_offset_text": normalized_result.offset_text,
            "punctuation_policy": raw_result.punctuation_policy,
            "normalization_transformations": [record.operation for record in normalized.records],
            "latency_ns": raw_result.elapsed_ns + normalized_result.elapsed_ns,
            "offset_warning": (
                "Raw and normalized offsets are separate coordinate systems; no cross-text offset "
                "mapping is claimed."
            ),
        }

    @app.post("/api/v1/claims", status_code=201)
    def submit_claim(request: ClaimIntakeRequest) -> dict[str, object]:
        acknowledgement = acknowledge_explicit_claim(request.statement)
        return {
            "submission_id": str(acknowledgement.submission_id),
            "raw_statement": acknowledgement.raw_statement,
            "received_at": acknowledgement.received_at,
            "accepted": acknowledgement.accepted,
            "status": acknowledgement.status.value,
            "persistence": acknowledgement.persistence,
        }

    @app.post("/api/v1/claims/process", response_model=ClaimProcessResponse)
    def process_claim(request: ClaimProcessRequest) -> ClaimProcessResponse:
        acknowledgement = acknowledge_explicit_claim(request.statement)
        result = claim_coordinator.process(acknowledgement, request.retrieval_mode)
        return _claim_process_response(result)

    @app.post("/api/v1/experiments/nli-sandbox", response_model=NLISandboxResponse)
    def nli_sandbox(request: NLISandboxRequest) -> NLISandboxResponse:
        """Run an optional model on user-provided text without admitting it as evidence."""

        response = sandbox_adapter.infer(
            NLIRequest(
                original_claim=request.claim,
                exact_evidence_passage=request.evidence_passage,
            )
        )
        return NLISandboxResponse(
            evidence_passage=request.evidence_passage,
            claim=request.claim,
            relation=response.relation.value if response.relation is not None else None,
            scores={relation.value: score for relation, score in response.scores.items()},
            model_identifier=response.model_identifier,
            model_version=response.model_version,
            status=response.status.value,
            error=response.error,
            warning=(
                "User-provided evidence is unverified. This experimental NLI result is not a "
                "factual verdict and does not create an admitted source."
            ),
        )

    @app.post("/api/experiments/retrieve")
    def retrieve_experiment(request: RetrieveRequest) -> dict[str, object]:
        corpus_id, hits, latency_ns = retrieve(request.text, request.candidate, request.top_k)
        return {
            "original_query": request.text,
            "method": request.candidate,
            "corpus_id": corpus_id,
            "latency_ns": latency_ns,
            "limitations": "Synthetic corpus only; retrieval scores are not truth confidence.",
            "results": [hit.__dict__ for hit in hits],
        }

    frontend_directory = os.getenv("AIML24_FRONTEND_DIST")
    if frontend_directory:
        attach_frontend(app, Path(frontend_directory))

    return app


@lru_cache(maxsize=4)
def _identifier_for(model_path: Path) -> FastTextLanguageIdentifier:
    return FastTextLanguageIdentifier(model_path)


def _raw_input(text: str) -> RawInput:
    return RawInput(text=text, received_at=datetime.now(UTC), source_label="local-workbench")


def _scripts(spans: tuple[ScriptSpan, ...]) -> list[dict[str, object]]:
    return [
        {
            "script": span.script.value,
            "start_char": span.start_char,
            "end_char": span.end_char,
            "text": span.text,
        }
        for span in spans
    ]


def _tokens(result: TokenizationResult) -> list[dict[str, object]]:
    return [
        {
            "text": token.text,
            "start_char": token.start_char,
            "end_char": token.end_char,
            "kind": token.kind,
        }
        for token in result.tokens
    ]


def _claim_process_response(result: ProcessingResult) -> ClaimProcessResponse:
    return ClaimProcessResponse(
        original_claim=result.original_claim,
        submission_id=result.submission_id,
        persistence=result.persistence,
        retrieval_mode=result.retrieval_mode,
        processing_status=result.processing_status,
        corpus_id=result.corpus_id,
        retrieved_passages=[
            RetrievedPassageResponse(
                passage_id=item.passage_id,
                excerpt=item.excerpt,
                source_url=item.source.source_identifier,
                publisher=item.source.publisher,
                language=item.language.value,
                published_at=item.source.published_at,
                retrieval_method=item.retrieval_method,
                retrieval_score=item.retrieval_score,
                temporal_notice=item.source.temporal_notice,
                bm25_rank=item.bm25_rank,
                semantic_rank=item.semantic_rank,
                parent_passage_id=item.parent_passage_id,
                start_char=item.start_char,
                end_char=item.end_char,
                excerpt_sha256=item.excerpt_sha256,
                document_id=item.source.document_id,
                title=item.source.title,
                capture_ref=item.source.capture_ref,
                capture_sha256=item.source.capture_sha256,
                parent_excerpt_id=item.source.parent_excerpt_id,
                parent_excerpt_sha256=item.source.parent_excerpt_sha256,
                coordinate_system="retained_excerpt_characters"
                if item.start_char is not None
                else None,
                admission_record_id=item.source.parent_excerpt_id,
            )
            for item in result.retrieved_passages
        ],
        evidence_assessments=[
            EvidenceAssessmentResponse(
                passage_id=item.passage_id,
                readiness=item.readiness,
                provenance_status=item.provenance_status,
                integrity_status=item.integrity_status,
                temporal_status=item.temporal_status,
                retrieval_relevance=item.retrieval_relevance,
                reasons=list(item.reasons),
                provenance_verification=item.provenance_verification,
            )
            for item in result.evidence_assessments
        ],
        relevance_decisions=[
            {"passage_id": passage_id, "status": status.value}
            for passage_id, status in result.relevance_decisions
        ],
        nli_invocations=[
            NLIInvocationResponse(
                passage_id=item.passage_id,
                status=item.status,
                relation=item.relation,
                model_identifier=item.model_identifier,
                model_version=item.model_version,
                error=item.error,
                scores=item.scores,
            )
            for item in result.nli_invocations
        ],
        blocking_reasons=list(result.blocking_reasons),
    )


app = create_app()

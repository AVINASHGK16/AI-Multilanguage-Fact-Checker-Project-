from datetime import UTC, datetime

import pytest

from aiml24.claim_processing.intake import acknowledge_explicit_claim
from aiml24.contracts.models import LanguageCode
from aiml24.evidence_evaluation.assessment import (
    CandidatePassage,
    SourceProvenanceStatus,
    SourceRecord,
)
from aiml24.evidence_evaluation.nli import (
    NLIInferenceStatus,
    NLIRelation,
    NLIRequest,
    NLIResponse,
    UnavailableNLIAdapter,
)
from aiml24.orchestration.synchronous import (
    ProcessingStatus,
    RetrievalBatch,
    RetrievalMode,
    SynchronousClaimCoordinator,
)


@pytest.fixture(autouse=True)
def stub_external_provenance(monkeypatch: pytest.MonkeyPatch) -> None:
    """Existing coordinator unit tests use a clearly test-only provider."""
    monkeypatch.setattr(
        "aiml24.orchestration.synchronous.assess_relevance",
        lambda *args: (
            __import__(
                "aiml24.orchestration.relevance", fromlist=["RelevanceStatus"]
            ).RelevanceStatus.RELEVANT_CANDIDATE
        ),
    )
    monkeypatch.setattr(
        "aiml24.evidence_evaluation.provenance.verify_provenance",
        lambda candidate: (True, "test-only stub"),
    )


class FixedProvider:
    def __init__(self, mode: RetrievalMode, batch: RetrievalBatch) -> None:
        self.mode = mode
        self.batch = batch
        self.received_claims: list[str] = []

    def retrieve_candidates(self, original_claim: str) -> RetrievalBatch:
        self.received_claims.append(original_claim)
        return self.batch


class RecordingNLI:
    def __init__(self) -> None:
        self.requests: list[NLIRequest] = []

    def infer(self, request: NLIRequest) -> NLIResponse:
        self.requests.append(request)
        return NLIResponse(
            relation=NLIRelation.NEUTRAL,
            scores={NLIRelation.NEUTRAL: 1.0},
            model_identifier="test-only-nli",
            model_version="test-only",
            status=NLIInferenceStatus.COMPLETED,
        )


def _candidate(
    status: SourceProvenanceStatus = SourceProvenanceStatus.ADMITTED_VERIFIED,
    excerpt: str = "ಕರ್ನಾಟಕ ಸರ್ಕಾರವು ₹50,000 ನೀಡುವುದಿಲ್ಲ.",
    recorded_excerpt: str | None = None,
    published_at: datetime | None = datetime(2026, 1, 1, tzinfo=UTC),
) -> CandidatePassage:
    return CandidatePassage(
        passage_id="test-passage",
        excerpt=excerpt,
        source=SourceRecord(
            source_identifier="test://admitted-source",
            publisher="Synthetic test provider",
            provenance_status=status,
            recorded_excerpt=excerpt if recorded_excerpt is None else recorded_excerpt,
            published_at=published_at,
        ),
        retrieval_method="test",
        retrieval_score=1.0,
        language=LanguageCode.KANNADA,
    )


@pytest.mark.parametrize("claim", ["ಕನ್ನಡ ಹೇಳಿಕೆ", "हिंदी दावा", "  English claim\n"])
def test_synthetic_mode_preserves_original_claim_and_never_calls_nli(claim: str) -> None:
    coordinator = SynchronousClaimCoordinator()
    result = coordinator.process(
        acknowledge_explicit_claim(claim), RetrievalMode.SYNTHETIC_EXPERIMENT
    )

    assert result.original_claim == claim
    assert result.processing_status == ProcessingStatus.SYNTHETIC_EXPERIMENT_COMPLETE
    assert result.nli_invocations == ()
    assert all(item.readiness.value == "excluded" for item in result.evidence_assessments)


def test_real_mode_reports_not_ready_without_synthetic_fallback() -> None:
    result = SynchronousClaimCoordinator().process(
        acknowledge_explicit_claim("A real-source claim"), RetrievalMode.REAL_SOURCE
    )

    assert result.processing_status == ProcessingStatus.CORPUS_NOT_READY
    assert result.corpus_id is None
    assert result.evidence_assessments == ()
    assert "No independently admitted" in result.blocking_reasons[0]


@pytest.mark.parametrize(
    ("requested_mode", "returned_batch_mode"),
    [
        (RetrievalMode.REAL_SOURCE, RetrievalMode.SYNTHETIC_EXPERIMENT),
        (RetrievalMode.SYNTHETIC_EXPERIMENT, RetrievalMode.REAL_SOURCE),
    ],
)
def test_mismatched_provider_batch_mode_fails_closed_before_assessment_or_nli(
    requested_mode: RetrievalMode, returned_batch_mode: RetrievalMode
) -> None:
    provider = FixedProvider(
        requested_mode,
        RetrievalBatch(returned_batch_mode, "wrong-corpus", (_candidate(),), True),
    )
    nli = RecordingNLI()
    coordinator = SynchronousClaimCoordinator(
        synthetic_provider=provider
        if requested_mode == RetrievalMode.SYNTHETIC_EXPERIMENT
        else None,
        real_source_provider=provider if requested_mode == RetrievalMode.REAL_SOURCE else None,
        nli_adapter=nli,
    )

    result = coordinator.process(acknowledge_explicit_claim("  exact claim\n"), requested_mode)

    assert result.processing_status == ProcessingStatus.PROVIDER_CONTRACT_ERROR
    assert result.retrieval_mode == requested_mode
    assert result.original_claim == "  exact claim\n"
    assert result.persistence == "not_persisted"
    assert result.evidence_assessments == ()
    assert result.nli_invocations == ()
    assert nli.requests == []
    assert "not requested mode" in result.blocking_reasons[0]


def test_mismatched_selected_provider_declaration_is_not_called() -> None:
    provider = FixedProvider(
        RetrievalMode.SYNTHETIC_EXPERIMENT,
        RetrievalBatch(RetrievalMode.REAL_SOURCE, "test-corpus", (_candidate(),), True),
    )
    result = SynchronousClaimCoordinator(real_source_provider=provider).process(
        acknowledge_explicit_claim("claim"), RetrievalMode.REAL_SOURCE
    )

    assert result.processing_status == ProcessingStatus.PROVIDER_CONTRACT_ERROR
    assert provider.received_claims == []


@pytest.mark.parametrize(
    "candidate",
    [
        _candidate(recorded_excerpt="altered source record"),
        _candidate(status=SourceProvenanceStatus.WITHDRAWN),
        _candidate(published_at=datetime(2026, 1, 1)),
    ],
)
def test_ineligible_evidence_never_reaches_nli(candidate: CandidatePassage) -> None:
    batch = RetrievalBatch(RetrievalMode.REAL_SOURCE, "test-corpus", (candidate,), True)
    provider = FixedProvider(RetrievalMode.REAL_SOURCE, batch)
    nli = RecordingNLI()
    coordinator = SynchronousClaimCoordinator(real_source_provider=provider, nli_adapter=nli)

    result = coordinator.process(acknowledge_explicit_claim("claim"), RetrievalMode.REAL_SOURCE)

    assert result.processing_status == ProcessingStatus.EVIDENCE_NOT_ELIGIBLE
    assert nli.requests == []


def test_eligible_test_provider_reaches_unavailable_nli_without_prediction() -> None:
    passage = _candidate()
    provider = FixedProvider(
        RetrievalMode.REAL_SOURCE,
        RetrievalBatch(RetrievalMode.REAL_SOURCE, "test-corpus", (passage,), True),
    )
    result = SynchronousClaimCoordinator(
        real_source_provider=provider, nli_adapter=UnavailableNLIAdapter()
    ).process(acknowledge_explicit_claim("  claim exactly  "), RetrievalMode.REAL_SOURCE)

    assert result.processing_status == ProcessingStatus.NLI_UNAVAILABLE
    assert result.nli_invocations[0].status == NLIInferenceStatus.UNAVAILABLE
    assert result.nli_invocations[0].relation is None


def test_test_only_provider_demonstrates_handoff_without_a_verdict() -> None:
    passage = _candidate(excerpt="Exact evidence")
    provider = FixedProvider(
        RetrievalMode.REAL_SOURCE,
        RetrievalBatch(RetrievalMode.REAL_SOURCE, "test-corpus", (passage,), True),
    )
    nli = RecordingNLI()
    result = SynchronousClaimCoordinator(real_source_provider=provider, nli_adapter=nli).process(
        acknowledge_explicit_claim("Exact claim"), RetrievalMode.REAL_SOURCE
    )

    assert provider.received_claims == ["Exact claim"]
    assert nli.requests[0].original_claim == "Exact claim"
    assert nli.requests[0].exact_evidence_passage == "Exact evidence"
    assert result.processing_status == ProcessingStatus.NLI_COMPLETED_NO_VERDICT
    assert result.nli_invocations[0].relation == "neutral"

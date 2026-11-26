from datetime import UTC, datetime, tzinfo

import pytest

from aiml24.contracts.models import LanguageCode
from aiml24.evidence_evaluation.assessment import (
    CandidatePassage,
    EvaluationReadiness,
    PassageIntegrityStatus,
    SourceProvenanceStatus,
    SourceRecord,
    TemporalStatus,
    assess_evidence,
)
from aiml24.evidence_evaluation.nli import (
    NLIAdapter,
    NLIInferenceStatus,
    NLIRelation,
    NLIRequest,
    NLIResponse,
    UnavailableNLIAdapter,
)


@pytest.fixture(autouse=True)
def stub_external_provenance(monkeypatch: pytest.MonkeyPatch) -> None:
    """These pre-existing M4 unit tests isolate assessment from filesystem provenance."""
    monkeypatch.setattr(
        "aiml24.evidence_evaluation.provenance.verify_provenance",
        lambda candidate: (True, "test-only stub"),
    )


def _source(
    status: SourceProvenanceStatus = SourceProvenanceStatus.ADMITTED_VERIFIED,
    excerpt: str | None = "ಕರ್ನಾಟಕ ಸರ್ಕಾರವು ₹50,000 ನೀಡುವುದಿಲ್ಲ.",
    published_at: datetime | None = datetime(2026, 1, 1, tzinfo=UTC),
    source_identifier: str = "test://m4-e1/source-1",
    **kwargs: bool,
) -> SourceRecord:
    """Synthetic test record only; this is not a PIB or human-review approval."""

    return SourceRecord(
        source_identifier=source_identifier,
        publisher="Synthetic test publisher",
        provenance_status=status,
        recorded_excerpt=excerpt,
        published_at=published_at,
        **kwargs,
    )


def _candidate(
    source: SourceRecord, excerpt: str | None = None, score: float | None = 1.0
) -> CandidatePassage:
    return CandidatePassage(
        passage_id="test-passage-1",
        excerpt=source.recorded_excerpt if excerpt is None else excerpt,
        source=source,
        retrieval_method="BM25",
        retrieval_score=score,
        language=LanguageCode.KANNADA,
    )


def test_eligible_passage_preserves_exact_unicode_claim_and_excerpt() -> None:
    claim = "  ಕರ್ನಾಟಕ ಸರ್ಕಾರವು ₹50,000 ನೀಡುವುದಿಲ್ಲ.\n"
    passage = "ಕರ್ನಾಟಕ ಸರ್ಕಾರವು ₹50,000 ನೀಡುವುದಿಲ್ಲ."
    assessment = assess_evidence(claim, _candidate(_source(excerpt=passage)))

    assert assessment.original_claim == claim
    assert assessment.readiness == EvaluationReadiness.ELIGIBLE_FOR_FURTHER_EVALUATION
    assert assessment.integrity_status == PassageIntegrityStatus.VERIFIED
    assert assessment.retrieval_relevance.value == "lexical_candidate_only"


def test_pending_or_missing_provenance_needs_review_not_a_verdict() -> None:
    assessment = assess_evidence(
        "A claim", _candidate(_source(SourceProvenanceStatus.PENDING_REVIEW))
    )

    assert assessment.readiness == EvaluationReadiness.NEEDS_REVIEW
    assert "not admitted" in " ".join(assessment.reasons)


def test_synthetic_and_withdrawn_sources_are_excluded() -> None:
    synthetic = assess_evidence("claim", _candidate(_source(SourceProvenanceStatus.SYNTHETIC)))
    withdrawn = assess_evidence("claim", _candidate(_source(SourceProvenanceStatus.WITHDRAWN)))

    assert synthetic.readiness == EvaluationReadiness.EXCLUDED
    assert withdrawn.readiness == EvaluationReadiness.EXCLUDED


def test_missing_and_ambiguous_dates_need_review() -> None:
    missing = assess_evidence("claim", _candidate(_source(published_at=None)))
    ambiguous = assess_evidence("claim", _candidate(_source(timezone_ambiguous=True)))
    outdated = assess_evidence("claim", _candidate(_source(potentially_outdated=True)))

    assert missing.temporal_status == TemporalStatus.UNKNOWN
    assert missing.readiness == EvaluationReadiness.NEEDS_REVIEW
    assert ambiguous.temporal_status == TemporalStatus.AMBIGUOUS
    assert ambiguous.readiness == EvaluationReadiness.NEEDS_REVIEW
    assert outdated.temporal_status == TemporalStatus.POTENTIALLY_OUTDATED
    assert outdated.readiness == EvaluationReadiness.NEEDS_REVIEW


def test_naive_or_undefined_offset_dates_are_ambiguous() -> None:
    class UndefinedOffset(tzinfo):
        def utcoffset(self, dt: datetime | None) -> None:
            return None

        def dst(self, dt: datetime | None) -> None:
            return None

        def tzname(self, dt: datetime | None) -> str:
            return "undefined-offset"

    naive = assess_evidence("claim", _candidate(_source(published_at=datetime(2026, 1, 1))))
    undefined_offset = assess_evidence(
        "claim", _candidate(_source(published_at=datetime(2026, 1, 1, tzinfo=UndefinedOffset())))
    )

    assert naive.temporal_status == TemporalStatus.AMBIGUOUS
    assert naive.readiness == EvaluationReadiness.NEEDS_REVIEW
    assert undefined_offset.temporal_status == TemporalStatus.AMBIGUOUS
    assert undefined_offset.readiness == EvaluationReadiness.NEEDS_REVIEW


def test_synthetic_identifier_is_excluded_even_if_mislabelled_admitted() -> None:
    source = _source(source_identifier="synthetic://m3-e1/mislabelled")
    assessment = assess_evidence("claim", _candidate(source))

    assert source.provenance_status == SourceProvenanceStatus.ADMITTED_VERIFIED
    assert assessment.readiness == EvaluationReadiness.EXCLUDED
    assert "explicitly synthetic" in " ".join(assessment.reasons)


def test_altered_or_empty_excerpt_is_excluded() -> None:
    altered = assess_evidence("claim", _candidate(_source(), excerpt="₹50,000 will be given."))
    empty = assess_evidence("claim", _candidate(_source(), excerpt=""))

    assert altered.integrity_status == PassageIntegrityStatus.ALTERED
    assert altered.readiness == EvaluationReadiness.EXCLUDED
    assert empty.integrity_status == PassageIntegrityStatus.EMPTY
    assert empty.readiness == EvaluationReadiness.EXCLUDED


def test_missing_recorded_excerpt_needs_review() -> None:
    assessment = assess_evidence(
        "claim", _candidate(_source(excerpt=None), excerpt="unanchored excerpt")
    )

    assert assessment.integrity_status == PassageIntegrityStatus.MISSING_REFERENCE
    assert assessment.readiness == EvaluationReadiness.NEEDS_REVIEW


def test_relevant_looking_contradiction_is_not_interpreted_without_nli() -> None:
    source = _source(excerpt="The government will not give ₹50,000.")
    assessment = assess_evidence("The government will give ₹50,000.", _candidate(source))

    assert assessment.readiness == EvaluationReadiness.ELIGIBLE_FOR_FURTHER_EVALUATION
    assert assessment.retrieval_relevance.value == "lexical_candidate_only"
    assert all("contradict" not in reason for reason in assessment.reasons)


def test_unavailable_adapter_returns_no_invented_prediction() -> None:
    request = NLIRequest(
        original_claim="यह दावा नहीं है।",
        exact_evidence_passage="यह साक्ष्य है।",
        claim_language=LanguageCode.HINDI,
        evidence_language=LanguageCode.HINDI,
    )
    result = UnavailableNLIAdapter().infer(request)

    assert request.original_claim == "यह दावा नहीं है।"
    assert result.status == NLIInferenceStatus.UNAVAILABLE
    assert result.relation is None
    assert result.scores == {}


def test_protocol_accepts_a_clearly_local_test_stub() -> None:
    class StubNLI:
        def infer(self, request: NLIRequest) -> NLIResponse:
            return NLIResponse(
                relation=NLIRelation.NEUTRAL,
                scores={NLIRelation.NEUTRAL: 1.0},
                model_identifier="test-stub",
                model_version="test-only",
                status=NLIInferenceStatus.COMPLETED,
            )

    adapter: NLIAdapter = StubNLI()
    result = adapter.infer(NLIRequest("claim", "passage"))

    assert result.model_identifier == "test-stub"
    assert result.relation == NLIRelation.NEUTRAL

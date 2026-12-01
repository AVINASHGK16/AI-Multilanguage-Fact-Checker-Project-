from aiml24.claim_processing.intake import acknowledge_explicit_claim
from aiml24.orchestration.relevance import RelevanceStatus, assess_relevance
from aiml24.orchestration.synchronous import (
    RetrievalBatch,
    RetrievalMode,
    SynchronousClaimCoordinator,
)
from tests.unit.test_synchronous_orchestration import FixedProvider, RecordingNLI, _candidate


def test_known_scheme_mismatch_never_reaches_nli(monkeypatch):
    monkeypatch.setattr(
        "aiml24.evidence_evaluation.provenance.verify_provenance", lambda _: (True, "test-only")
    )
    candidate = _candidate(excerpt="NMMSS provides ₹12,000 annually.")
    provider = FixedProvider(
        RetrievalMode.REAL_SOURCE,
        RetrievalBatch(RetrievalMode.REAL_SOURCE, "test", (candidate,), True),
    )
    nli = RecordingNLI()
    result = SynchronousClaimCoordinator(real_source_provider=provider, nli_adapter=nli).process(
        acknowledge_explicit_claim("पीएम विद्यालक्ष्मी मेधावी छात्रों को वित्तीय सहायता देता है।"),
        RetrievalMode.REAL_SOURCE,
    )
    assert result.processing_status == "insufficient_relevant_evidence"
    assert result.relevance_decisions == (
        (candidate.passage_id, RelevanceStatus.IDENTIFIABLE_TOPIC_MISMATCH),
    )
    assert nli.requests == []


def test_same_scheme_can_reach_nli_and_amount_mismatch_is_not_a_topic_filter(monkeypatch):
    monkeypatch.setattr(
        "aiml24.evidence_evaluation.provenance.verify_provenance", lambda _: (True, "test-only")
    )
    candidate = _candidate(excerpt="NMMSS provides ₹12,000 annually.")
    provider = FixedProvider(
        RetrievalMode.REAL_SOURCE,
        RetrievalBatch(RetrievalMode.REAL_SOURCE, "test", (candidate,), True),
    )
    nli = RecordingNLI()
    result = SynchronousClaimCoordinator(real_source_provider=provider, nli_adapter=nli).process(
        acknowledge_explicit_claim("NMMSS gives ₹50,000."), RetrievalMode.REAL_SOURCE
    )
    assert result.processing_status == "nli_completed_no_verdict"
    assert nli.requests[0].exact_evidence_passage == candidate.excerpt


def test_unknown_and_ambiguous_schemes_stay_uncertain():
    assert assess_relevance("PM-Vidyalaxmi helps", "A scholarship exists") == "relevance_uncertain"
    assert assess_relevance("A scheme helps", "NMMSS helps") == "relevance_uncertain"
    assert assess_relevance("PM Vidyalaxmi and NMMSS", "NMMSS helps") == "relevance_uncertain"
    assert (
        assess_relevance("PM-Vidyalaxmi", "पीएम विद्यालक्ष्मी provides help") == "relevant_candidate"
    )

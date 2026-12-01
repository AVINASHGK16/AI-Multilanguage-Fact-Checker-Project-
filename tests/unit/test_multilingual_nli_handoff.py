"""Language hints must reach real NLI requests without changing claim text."""

import pytest
from fastapi.testclient import TestClient

from aiml24.claim_processing.intake import acknowledge_explicit_claim
from aiml24.contracts.models import LanguageCode
from aiml24.orchestration.synchronous import (
    RetrievalBatch,
    RetrievalMode,
    SynchronousClaimCoordinator,
)
from aiml24.workbench.api import create_app
from tests.unit.test_synchronous_orchestration import FixedProvider, RecordingNLI, _candidate


@pytest.mark.parametrize(
    ("claim", "language"),
    [
        ("NMMSS provides ₹12,000 to eligible students.", LanguageCode.ENGLISH),
        ("NMMSS योजना के तहत छात्रों को छात्रवृत्ति मिलती है।", LanguageCode.HINDI),
        ("NMMSS ಯೋಜನೆಯಡಿ ವಿದ್ಯಾರ್ಥಿಗಳಿಗೆ ವಿದ್ಯಾರ್ಥಿವೇತನ ನೀಡಲಾಗುತ್ತದೆ.", LanguageCode.KANNADA),
    ],
)
def test_explicit_language_reaches_nli_without_mutation(
    monkeypatch: pytest.MonkeyPatch, claim: str, language: LanguageCode
) -> None:
    monkeypatch.setattr(
        "aiml24.evidence_evaluation.provenance.verify_provenance",
        lambda _: (True, "test-only provenance stub"),
    )
    candidate = _candidate(excerpt="NMMSS provides ₹12,000 to eligible students.")
    provider = FixedProvider(
        RetrievalMode.REAL_SOURCE,
        RetrievalBatch(RetrievalMode.REAL_SOURCE, "test-only", (candidate,), True),
    )
    nli = RecordingNLI()
    result = SynchronousClaimCoordinator(real_source_provider=provider, nli_adapter=nli).process(
        acknowledge_explicit_claim(claim), RetrievalMode.REAL_SOURCE, claim_language=language
    )
    assert result.original_claim == claim
    assert result.processing_status == "nli_completed_no_verdict"
    assert len(nli.requests) == 1
    assert nli.requests[0].claim_language == language
    assert nli.requests[0].original_claim == claim
    assert nli.requests[0].exact_evidence_passage == candidate.excerpt
    assert nli.requests[0].evidence_language == candidate.language


@pytest.mark.parametrize("language", ["en", "hi", "kn", "und"])
def test_api_passes_explicit_language_hint(monkeypatch: pytest.MonkeyPatch, language: str) -> None:
    coordinator = SynchronousClaimCoordinator()
    original = coordinator.process
    passed: list[LanguageCode] = []

    def capture(acknowledgement, mode, claim_language=LanguageCode.UNKNOWN):
        passed.append(claim_language)
        return original(acknowledgement, mode, claim_language=claim_language)

    monkeypatch.setattr(coordinator, "process", capture)
    text = "  NMMSS योजना ವಿದ್ಯಾರ್ಥಿ ₹12,000  "
    response = TestClient(create_app(coordinator=coordinator)).post(
        "/api/v1/claims/process",
        json={"statement": text, "claim_language": language},
    )
    assert response.status_code == 200
    assert response.json()["original_claim"] == text
    assert passed == [LanguageCode(language)]


def test_api_defaults_unknown_and_rejects_unrecognized_language(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    coordinator = SynchronousClaimCoordinator()
    original = coordinator.process
    passed: list[LanguageCode] = []

    def capture(acknowledgement, mode, claim_language=LanguageCode.UNKNOWN):
        passed.append(claim_language)
        return original(acknowledgement, mode, claim_language=claim_language)

    monkeypatch.setattr(coordinator, "process", capture)
    client = TestClient(create_app(coordinator=coordinator))
    assert client.post("/api/v1/claims/process", json={"statement": "A claim"}).status_code == 200
    assert passed == [LanguageCode.UNKNOWN]
    assert (
        client.post(
            "/api/v1/claims/process", json={"statement": "A claim", "claim_language": "fr"}
        ).status_code
        == 422
    )
    assert len(passed) == 1


def test_cross_topic_remains_blocked_even_with_language_hint(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "aiml24.evidence_evaluation.provenance.verify_provenance",
        lambda _: (True, "test-only provenance stub"),
    )
    candidate = _candidate(excerpt="NMMSS provides ₹12,000 annually.")
    provider = FixedProvider(
        RetrievalMode.REAL_SOURCE,
        RetrievalBatch(RetrievalMode.REAL_SOURCE, "test-only", (candidate,), True),
    )
    nli = RecordingNLI()
    result = SynchronousClaimCoordinator(real_source_provider=provider, nli_adapter=nli).process(
        acknowledge_explicit_claim("पीएम विद्यालक्ष्मी छात्रों को वित्तीय सहायता देती है।"),
        RetrievalMode.REAL_SOURCE,
        claim_language=LanguageCode.HINDI,
    )
    assert result.processing_status == "insufficient_relevant_evidence"
    assert nli.requests == []

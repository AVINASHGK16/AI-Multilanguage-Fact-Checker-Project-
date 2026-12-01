from pathlib import Path

import pytest

from aiml24.claim_processing.intake import acknowledge_explicit_claim
from aiml24.evidence_evaluation.nli import NLIInferenceStatus, NLIRelation, NLIRequest, NLIResponse
from aiml24.orchestration.synchronous import RetrievalMode, SynchronousClaimCoordinator
from aiml24.retrieval.hybrid_provider import PIBHybridProvider
from aiml24.retrieval.semantic import ModelUnavailableError


@pytest.fixture(autouse=True)
def stub_relevance_for_handoff_tests(monkeypatch: pytest.MonkeyPatch) -> None:
    from aiml24.orchestration.relevance import RelevanceStatus

    monkeypatch.setattr(
        "aiml24.orchestration.synchronous.assess_relevance",
        lambda *args: RelevanceStatus.RELEVANT_CANDIDATE,
    )


class Encoder:
    def encode(self, text: str) -> tuple[float, ...]:
        return (1.0,) + (0.0,) * 383


class MissingEncoder:
    def encode(self, text: str) -> tuple[float, ...]:
        raise ModelUnavailableError("test missing E5")


class Recorder:
    def __init__(self) -> None:
        self.requests: list[NLIRequest] = []

    def infer(self, request: NLIRequest) -> NLIResponse:
        self.requests.append(request)
        return NLIResponse(
            NLIRelation.NEUTRAL,
            {NLIRelation.NEUTRAL: 1.0},
            "test-only",
            "test",
            NLIInferenceStatus.COMPLETED,
        )


@pytest.mark.parametrize(
    "claim", ["  ವಿದ್ಯಾರ್ಥಿಗಳ student assistance\n", "छात्र student assistance", "student assistance"]
)
def test_hybrid_handoff_preserves_inputs(claim: str) -> None:
    fixtures = Path(__file__).parents[1] / "fixtures"
    provider = PIBHybridProvider(fixtures / "m3_e2_test_only_admitted.json", fixtures, Encoder())
    nli = Recorder()
    result = SynchronousClaimCoordinator(real_source_provider=provider, nli_adapter=nli).process(
        acknowledge_explicit_claim(claim), RetrievalMode.REAL_SOURCE
    )
    assert result.original_claim == claim
    assert result.processing_status == "nli_completed_no_verdict"
    assert result.nli_invocations[0].relation == "neutral"
    assert result.retrieved_passages[0].passage_id == "test-pib-001"
    assert result.retrieved_passages[0].source.source_identifier == "https://example.test/pib-001"
    assert nli.requests[0].original_claim == claim
    assert nli.requests[0].exact_evidence_passage == result.retrieved_passages[0].excerpt
    assert result.retrieved_passages[0].semantic_rank == 1


def test_missing_e5_is_not_corpus_not_ready() -> None:
    fixtures = Path(__file__).parents[1] / "fixtures"
    provider = PIBHybridProvider(
        fixtures / "m3_e2_test_only_admitted.json", fixtures, MissingEncoder()
    )
    result = SynchronousClaimCoordinator(real_source_provider=provider).process(
        acknowledge_explicit_claim("student"), RetrievalMode.REAL_SOURCE
    )
    assert result.processing_status == "retrieval_unavailable"
    assert not result.nli_invocations


def test_pending_corpus_and_unavailable_nli(tmp_path: Path) -> None:
    import json

    fixtures = Path(__file__).parents[1] / "fixtures"
    payload = json.loads((fixtures / "m3_e2_test_only_admitted.json").read_text(encoding="utf-8"))
    payload["passages"][0]["admission_status"] = "pending_human_review"
    manifest = tmp_path / "pending.json"
    manifest.write_text(json.dumps(payload), encoding="utf-8")
    provider = PIBHybridProvider(manifest, fixtures, Encoder())
    result = SynchronousClaimCoordinator(real_source_provider=provider).process(
        acknowledge_explicit_claim("student"), RetrievalMode.REAL_SOURCE
    )
    assert result.processing_status == "corpus_not_ready"
    provider = PIBHybridProvider(fixtures / "m3_e2_test_only_admitted.json", fixtures, Encoder())
    result = SynchronousClaimCoordinator(real_source_provider=provider).process(
        acknowledge_explicit_claim("student"), RetrievalMode.REAL_SOURCE
    )
    assert result.processing_status == "nli_unavailable"
    assert result.nli_invocations[0].relation is None


def test_duplicate_admitted_ids_fail_closed(tmp_path: Path) -> None:
    import json

    fixtures = Path(__file__).parents[1] / "fixtures"
    payload = json.loads((fixtures / "m3_e2_test_only_admitted.json").read_text(encoding="utf-8"))
    payload["passages"].append(dict(payload["passages"][0]))
    manifest = tmp_path / "duplicate.json"
    manifest.write_text(json.dumps(payload), encoding="utf-8")
    batch = PIBHybridProvider(manifest, fixtures, Encoder()).retrieve_candidates("student")
    assert not batch.corpus_ready
    assert "duplicate" in batch.blocking_reasons[0]

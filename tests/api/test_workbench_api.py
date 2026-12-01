from pathlib import Path

from fastapi.testclient import TestClient

from aiml24.orchestration.synchronous import SynchronousClaimCoordinator
from aiml24.retrieval.real_source import M3E2RealSourceProvider
from aiml24.workbench.api import create_app


def test_health_and_unicode_normalization_round_trip() -> None:
    client = TestClient(create_app())

    assert client.get("/api/health").json()["status"] == "ok"
    response = client.post(
        "/api/experiments/normalize",
        json={"text": "Café\u00a0ಬೆಂಗಳೂರು\r\n42", "candidate": "A"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["raw_text"] == "Café\u00a0ಬೆಂಗಳೂರು\r\n42"
    assert body["processed_text"] == "Café ಬೆಂಗಳೂರು\n42"


def test_script_endpoint_preserves_kannada_hindi_and_english() -> None:
    client = TestClient(create_app())
    text = "ಬೆಂಗಳೂರು Metro दिल्ली"

    response = client.post("/api/experiments/language", json={"text": text, "experiment": "script"})

    assert response.status_code == 200
    body = response.json()
    assert body["raw_text"] == text
    assert {item["script"] for item in body["scripts"]} == {"Knda", "Latn", "Deva"}


def test_fasttext_missing_model_returns_explicit_error(tmp_path: Path) -> None:
    client = TestClient(create_app(tmp_path / "missing.ftz"))

    response = client.post("/api/experiments/language", json={"text": "English text"})

    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "model_unavailable"


def test_input_size_and_unknown_fields_are_rejected() -> None:
    client = TestClient(create_app())

    too_large = client.post("/api/experiments/normalize", json={"text": "x" * 10_001})
    unknown = client.post("/api/experiments/normalize", json={"text": "ok", "extra": True})

    assert too_large.status_code == 422
    assert unknown.status_code == 422


def test_indic_normalization_candidate_uses_explicit_hindi_configuration() -> None:
    client = TestClient(create_app())

    response = client.post(
        "/api/experiments/normalize",
        json={"text": "दिल्ली में कोई बदलाव नहीं हुआ।", "candidate": "B", "language": "hi"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["supported"] is True
    assert "matching hi script span" in body["transformations"][-1]["details"]


def test_tokenize_endpoint_reports_separate_raw_and_normalized_offsets() -> None:
    client = TestClient(create_app())
    text = "Café\u00a0₹1,250\r\nनहीं"

    response = client.post("/api/experiments/tokenize", json={"text": text, "candidate": "B"})

    assert response.status_code == 200
    body = response.json()
    assert body["raw_text"] == text
    assert body["normalized_text"] == "Café ₹1,250\nनहीं"
    assert body["raw_tokens"][0] == {
        "text": "Café",
        "start_char": 0,
        "end_char": 5,
        "kind": "word",
    }
    assert body["normalized_tokens"][0] == {
        "text": "Café",
        "start_char": 0,
        "end_char": 4,
        "kind": "word",
    }
    assert body["raw_tokens"][1] == {
        "text": "₹1,250",
        "start_char": 6,
        "end_char": 12,
        "kind": "currency",
    }
    assert body["normalized_tokens"][1] == {
        "text": "₹1,250",
        "start_char": 5,
        "end_char": 11,
        "kind": "currency",
    }
    assert "separate coordinate systems" in body["offset_warning"]


def test_retrieval_endpoint_returns_traceable_synthetic_results() -> None:
    response = TestClient(create_app()).post(
        "/api/experiments/retrieve", json={"text": "Karnataka government ₹50,000", "candidate": "B"}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["original_query"] == "Karnataka government ₹50,000"
    assert body["results"][0]["url"].startswith("synthetic://")
    assert "not truth confidence" in body["limitations"]


def test_retrieval_endpoint_rejects_empty_queries_and_invalid_top_k() -> None:
    client = TestClient(create_app())

    assert client.post("/api/experiments/retrieve", json={"text": "   "}).status_code == 422
    assert (
        client.post("/api/experiments/retrieve", json={"text": "query", "top_k": 6}).status_code
        == 422
    )


def test_claim_processing_endpoint_preserves_text_and_reports_real_corpus_not_ready() -> None:
    text = "  ಕರ್ನಾಟಕ ಸರ್ಕಾರದ ಹೇಳಿಕೆ\n"
    response = TestClient(create_app()).post(
        "/api/v1/claims/process", json={"statement": text, "retrieval_mode": "real_source"}
    )

    assert response.status_code == 200
    body = response.json()
    assert body["original_claim"] == text
    assert body["persistence"] == "not_persisted"
    assert body["processing_status"] == "corpus_not_ready"
    assert body["evidence_assessments"] == []


def test_claim_processing_endpoint_marks_synthetic_results_excluded_and_validates_input() -> None:
    client = TestClient(create_app())
    response = client.post(
        "/api/v1/claims/process",
        json={
            "statement": "Karnataka government ₹50,000",
            "retrieval_mode": "synthetic_experiment",
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["processing_status"] == "synthetic_experiment_complete"
    assert body["nli_invocations"] == []
    assert {item["readiness"] for item in body["evidence_assessments"]} == {"excluded"}
    assert client.post("/api/v1/claims/process", json={"statement": " \n "}).status_code == 422
    assert (
        client.post("/api/v1/claims/process", json={"statement": "ok", "unknown": True}).status_code
        == 422
    )


def test_claim_processing_exposes_test_only_admitted_passage_without_a_verdict() -> None:
    fixture = Path(__file__).parents[1] / "fixtures" / "m3_e2_test_only_admitted.json"
    coordinator = SynchronousClaimCoordinator(real_source_provider=M3E2RealSourceProvider(fixture))
    response = TestClient(create_app(coordinator=coordinator)).post(
        "/api/v1/claims/process",
        json={"statement": "student assistance", "retrieval_mode": "real_source"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["retrieved_passages"][0]["source_url"] == "https://example.test/pib-001"
    assert body["retrieved_passages"][0]["document_id"] == "test-only-document-001"
    assert body["retrieved_passages"][0]["capture_sha256"]
    assert body["retrieved_passages"][0]["coordinate_system"] == "retained_excerpt_characters"
    assert body["evidence_assessments"][0]["provenance_verification"] == "verified"
    assert body["evidence_assessments"][0]["readiness"] == "eligible_for_further_evaluation"
    assert body["processing_status"] == "insufficient_relevant_evidence"
    assert body["relevance_decisions"][0]["status"] == "relevance_uncertain"
    assert not body["nli_invocations"]
    assert "verdict" not in body


def test_nli_sandbox_preserves_manual_text_and_never_admits_it_as_evidence() -> None:
    evidence = "The deadline is 31 March."
    claim = "The deadline is not 31 March."
    response = TestClient(create_app()).post(
        "/api/v1/experiments/nli-sandbox",
        json={"evidence_passage": evidence, "claim": claim},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["evidence_passage"] == evidence
    assert body["claim"] == claim
    assert body["status"] == "unavailable"
    assert "unverified" in body["warning"].lower()

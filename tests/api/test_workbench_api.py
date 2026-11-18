from pathlib import Path

from fastapi.testclient import TestClient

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

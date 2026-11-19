from datetime import UTC, datetime
from pathlib import Path

from fastapi.testclient import TestClient

from aiml24.workbench.api import MAX_CLAIM_CHARS, create_app


def _client() -> TestClient:
    return TestClient(create_app())


def test_claim_intake_accepts_and_preserves_multilingual_statements() -> None:
    client = _client()
    statements = [
        "Karnataka government launched a new scheme.",
        "कर्नाटक सरकार ने नई योजना शुरू की।",
        "ಕರ್ನಾಟಕ ಸರ್ಕಾರವು ಹೊಸ ಯೋಜನೆಯನ್ನು ಪ್ರಾರಂಭಿಸಿತು.",
        "ಬೆಂಗಳೂರು Metro scheme बंद नहीं है.",
    ]

    for statement in statements:
        response = client.post("/api/v1/claims", json={"statement": statement})

        assert response.status_code == 201
        body = response.json()
        assert body["raw_statement"] == statement
        assert body["accepted"] is True
        assert body["status"] == "accepted_for_later_processing"
        assert body["persistence"] == "not_persisted"
        assert datetime.fromisoformat(body["received_at"]).tzinfo == UTC
        assert body["submission_id"]


def test_claim_intake_rejects_blank_structurally_invalid_and_oversized_requests() -> None:
    client = _client()

    requests = [
        ({"statement": ""}, 422),
        ({"statement": " \t\n "}, 422),
        ({"statement": "x" * (MAX_CLAIM_CHARS + 1)}, 422),
        ({"statement": 42}, 422),
        ({"statement": ["claim"]}, 422),
        ({"text": "missing statement"}, 422),
        ({"statement": "ok", "extra": True}, 422),
    ]
    for payload, expected_status in requests:
        assert client.post("/api/v1/claims", json=payload).status_code == expected_status

    invalid_json = client.post(
        "/api/v1/claims",
        content=b'{"statement":',
        headers={"Content-Type": "application/json"},
    )
    assert invalid_json.status_code == 422


def test_claim_intake_includes_boundary_values_and_duplicate_acknowledgements() -> None:
    client = _client()
    boundary = "क" * MAX_CLAIM_CHARS

    first = client.post("/api/v1/claims", json={"statement": boundary})
    second = client.post("/api/v1/claims", json={"statement": boundary})

    assert first.status_code == 201
    assert second.status_code == 201
    assert first.json()["raw_statement"] == boundary
    assert first.json()["submission_id"] != second.json()["submission_id"]


def test_claim_intake_is_not_persisted_across_app_restart_and_has_no_m2_b_gate() -> None:
    statement = "I think Bengaluru is beautiful."
    first = _client().post("/api/v1/claims", json={"statement": statement})
    restarted = _client().post("/api/v1/claims", json={"statement": statement})

    assert first.status_code == restarted.status_code == 201
    assert first.json()["raw_statement"] == restarted.json()["raw_statement"] == statement
    assert first.json()["submission_id"] != restarted.json()["submission_id"]
    assert first.json()["persistence"] == restarted.json()["persistence"] == "not_persisted"
    intake_source = Path("src/aiml24/claim_processing/intake.py").read_text(encoding="utf-8")
    assert "claim_detection" not in intake_source

import json
from datetime import UTC, datetime
from pathlib import Path

from aiml24.claim_processing.claim_detection import detect_candidate_a, detect_candidate_b
from aiml24.contracts.models import ClaimCheckability, RawInput

FIXTURE = Path(__file__).parents[1] / "fixtures" / "claim_detection_cases.json"


def _raw(text: str) -> RawInput:
    return RawInput(text=text, received_at=datetime.now(UTC))


def test_candidate_a_is_deliberately_conservative() -> None:
    result = detect_candidate_a(_raw("Did Karnataka government launch a scheme?"))

    assert result.classification is ClaimCheckability.UNCERTAIN
    assert result.candidate == "A"


def test_candidate_b_separates_checkability_from_truth() -> None:
    result = detect_candidate_b(_raw("Karnataka government launched a new scheme."))

    assert result.classification is ClaimCheckability.CHECKABLE_ASSERTION
    assert "truth" in result.rationale


def test_fixture_covers_requested_languages_and_categories() -> None:
    fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
    results = [
        detect_candidate_b(_raw(case["text"])).classification.value for case in fixture["cases"]
    ]

    assert len(fixture["cases"]) == 14
    assert results == [case["expected"] for case in fixture["cases"]]

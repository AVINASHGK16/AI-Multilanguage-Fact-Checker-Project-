import json
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import pytest
from pydantic import ValidationError

from aiml24.contracts import (
    ClaimIntakeAcknowledgement,
    ExtractedClaim,
    LanguageIdentificationResult,
    NormalizedInput,
    RawInput,
    RetrievedEvidence,
    VerificationResult,
)
from aiml24.contracts.models import LanguageCode, ScriptCode, Verdict


def test_raw_input_preserves_text_exactly() -> None:
    raw_text = "  ಬೆಂಗಳೂರು\nMetro  "
    raw = RawInput(text=raw_text, received_at=datetime.now(UTC))

    assert raw.text == raw_text


def test_normalized_input_retains_raw_text() -> None:
    input_id = uuid4()
    original = "यह दावा fake नहीं है"
    normalized = NormalizedInput(
        input_id=input_id,
        raw_text=original,
        normalized_text="यह दावा fake नहीं है",
        normalization_steps=["unicode_nfc"],
    )

    assert normalized.raw_text == original
    assert normalized.normalization_steps == ["unicode_nfc"]


def test_contracts_connect_by_identifiers() -> None:
    input_id = uuid4()
    claim = ExtractedClaim(
        input_id=input_id,
        text="No new tax was imposed.",
        language=LanguageCode.ENGLISH,
        start_char=0,
        end_char=24,
        extraction_confidence=0.5,
    )
    evidence = RetrievedEvidence(
        claim_id=claim.claim_id,
        source_url="https://example.org/report",
        publisher="Example Publisher",
        retrieved_at=datetime.now(UTC),
        excerpt="The report contains the relevant statement.",
        language=LanguageCode.ENGLISH,
    )
    result = VerificationResult(
        claim_id=claim.claim_id,
        verdict=Verdict.INSUFFICIENT_EVIDENCE,
        rationale="One source is not enough to determine the claim.",
        evidence_ids=[evidence.evidence_id],
        confidence=0.3,
    )

    assert result.evidence_ids == [evidence.evidence_id]


def test_language_result_accepts_code_mixing() -> None:
    result = LanguageIdentificationResult(
        input_id=uuid4(),
        primary_language=LanguageCode.UNKNOWN,
        scripts=[ScriptCode.KANNADA, ScriptCode.LATIN],
        confidence=0.7,
        is_code_mixed=True,
        secondary_languages=[LanguageCode.KANNADA, LanguageCode.ENGLISH],
    )

    assert result.is_code_mixed is True


def test_confidence_is_bounded() -> None:
    with pytest.raises(ValidationError):
        LanguageIdentificationResult(
            input_id=uuid4(),
            primary_language=LanguageCode.ENGLISH,
            scripts=[ScriptCode.LATIN],
            confidence=1.1,
        )


def test_claim_intake_acknowledgement_is_non_durable_and_preserves_exact_text() -> None:
    statement = "  ನಾನು ಇದನ್ನು ಪರಿಶೀಲಿಸಲು ಬಯಸುತ್ತೇನೆ.  "
    acknowledgement = ClaimIntakeAcknowledgement(
        raw_statement=statement,
        received_at=datetime.now(UTC),
    )

    assert acknowledgement.raw_statement == statement
    assert acknowledgement.persistence == "not_persisted"
    assert acknowledgement.accepted is True


def test_multilingual_fixture_coverage() -> None:
    fixture_path = Path(__file__).parents[1] / "fixtures" / "multilingual_inputs.json"
    fixtures = json.loads(fixture_path.read_text(encoding="utf-8"))
    coverage = {item for fixture in fixtures for item in fixture["coverage"]}

    assert {
        "Kannada",
        "Hindi",
        "English",
        "mixed_script",
        "negation",
        "date",
        "number",
        "named_entity",
    } <= coverage

import json
from datetime import UTC, datetime
from pathlib import Path

from aiml24.contracts.models import LanguageCode, RawInput
from aiml24.input_understanding.normalization import normalize_candidate_a, normalize_candidate_b


def _raw(text: str) -> RawInput:
    return RawInput(text=text, received_at=datetime.now(UTC))


def test_candidate_a_preserves_raw_and_records_every_step() -> None:
    raw = _raw("Café reported\r\n42 cases.")
    result = normalize_candidate_a(raw)

    assert raw.text == "Café reported\r\n42 cases."
    assert result.normalized.raw_text == raw.text
    assert result.normalized.normalized_text == "Café reported\n42 cases."
    assert [record.operation for record in result.records] == [
        "unicode_nfc",
        "conservative_whitespace",
    ]
    assert all(
        step.startswith(("unicode_nfc", "conservative_whitespace"))
        for step in result.normalized.normalization_steps
    )


def test_candidate_a_does_not_collapse_meaningful_whitespace() -> None:
    result = normalize_candidate_a(_raw("not  true\n\nstill not true"))

    assert result.normalized.normalized_text == "not  true\n\nstill not true"


def test_candidate_b_reports_english_as_unsupported_and_preserves_it() -> None:
    raw = _raw("India—reported 1,400,000 cases; not 1,500,000.")
    candidate_a = normalize_candidate_a(raw)
    candidate_b = normalize_candidate_b(raw, LanguageCode.ENGLISH)

    assert candidate_b.supported is False
    assert candidate_b.unsupported_reason is not None
    assert candidate_b.normalized.normalized_text == candidate_a.normalized.normalized_text
    assert candidate_b.records[-1].operation == "indic_nlp_library"


def test_candidate_b_preserves_latin_spans_in_kannada_input() -> None:
    raw = _raw("ಬೆಂಗಳೂರು Metro 2024")
    result = normalize_candidate_b(raw, LanguageCode.KANNADA)

    assert result.supported is True
    assert "Metro 2024" in result.normalized.normalized_text
    assert "matching kn script span" in result.records[-1].details


def test_candidate_b_handles_hindi_without_spelling_correction() -> None:
    raw = _raw("क़ानून में कोई बदलाव नहीं हुआ।")
    result = normalize_candidate_b(raw, LanguageCode.HINDI)

    assert result.normalized.raw_text == raw.text
    assert "कोई" in result.normalized.normalized_text
    assert result.records[-1].operation == "indic_nlp_library"


def test_normalization_fixture_covers_requested_categories() -> None:
    fixture_path = Path(__file__).parents[1] / "fixtures" / "normalization_cases.json"
    fixtures = json.loads(fixture_path.read_text(encoding="utf-8"))
    texts = "\n".join(case["text"] for case in fixtures)

    assert {"kn", "hi", "en", "und"} <= {case["language"] for case in fixtures}
    assert "not" in texts and "नहीं" in texts and "2,50,000" in texts
    assert "ಬೆಂಗಳೂರು" in texts and "दिल्ली" in texts and "India" in texts

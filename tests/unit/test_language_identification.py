import json
from datetime import UTC, datetime
from pathlib import Path

from aiml24.contracts.models import LanguageCode, RawInput, ScriptCode
from aiml24.input_understanding.language_identification import (
    detect_scripts_candidate_a,
    identify_fasttext_candidate_b,
    identify_script_aware_candidate_c,
)


def _raw(text: str) -> RawInput:
    return RawInput(text=text, received_at=datetime.now(UTC))


def test_script_baseline_reports_exact_spans_without_changing_raw_input() -> None:
    raw = _raw("ನಾನು laptop scheme")
    result = detect_scripts_candidate_a(raw)

    assert raw.text == "ನಾನು laptop scheme"
    assert [(span.start_char, span.end_char, span.script) for span in result.script_spans] == [
        (0, 4, ScriptCode.KANNADA),
        (5, 11, ScriptCode.LATIN),
        (12, 18, ScriptCode.LATIN),
    ]
    assert result.language_spans[1].language is None
    assert result.is_code_mixed is True


def test_candidate_c_identifies_explicit_romanized_indic_words_but_not_shared_latin_words() -> None:
    result = identify_script_aware_candidate_c(_raw("Naanu laptop scheme nodide"))

    assert [(span.text, span.language) for span in result.language_spans] == [
        ("Naanu", LanguageCode.KANNADA),
        ("laptop", None),
        ("scheme", None),
        ("nodide", LanguageCode.KANNADA),
    ]
    assert result.uncertain is True
    assert result.sentence_language is LanguageCode.KANNADA


def test_fasttext_candidate_reports_missing_model_instead_of_downloading_or_guessing() -> None:
    result = identify_fasttext_candidate_b(_raw("मैंने laptop पढ़ी"))

    assert result.available is False
    assert result.sentence_language is None
    assert "not run" in result.notes[0]


def test_fixture_contains_requested_code_mixed_and_regional_terms() -> None:
    fixture = Path(__file__).parents[1] / "fixtures" / "language_identification_cases.json"
    cases = json.loads(fixture.read_text(encoding="utf-8"))
    texts = "\n".join(case["text"] for case in cases)

    assert {"laptop", "government", "Naanu", "scheme"} <= set(texts.replace(".", "").split())
    assert "ಸರ್ಕಾರದ" in texts and "सरकार" in texts
    assert any(case["id"] == "romanized-hindi" for case in cases)

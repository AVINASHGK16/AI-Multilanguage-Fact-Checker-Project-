from datetime import UTC, datetime

from aiml24.contracts.models import RawInput
from aiml24.input_understanding.tokenization import tokenize_candidate_a, tokenize_candidate_b


def _raw(text: str) -> RawInput:
    return RawInput(text=text, received_at=datetime.now(UTC))


def test_whitespace_candidate_retains_attached_punctuation() -> None:
    result = tokenize_candidate_a(_raw("No, scheme!"), "No, scheme!")

    assert [(token.text, token.start_char, token.end_char) for token in result.tokens] == [
        ("No,", 0, 3),
        ("scheme!", 4, 11),
    ]


def test_structured_candidate_preserves_indic_words_dates_currency_and_negation() -> None:
    text = "ಯೋಜನೆ ಇಲ್ಲ. ₹1,250 on 2026-11-18; नहीं।"
    result = tokenize_candidate_b(_raw(text), text)

    assert [(token.text, token.kind) for token in result.tokens] == [
        ("ಯೋಜನೆ", "word"),
        ("ಇಲ್ಲ", "word"),
        (".", "punct"),
        ("₹1,250", "currency"),
        ("on", "word"),
        ("2026-11-18", "date"),
        (";", "punct"),
        ("नहीं", "word"),
        ("।", "punct"),
    ]
    assert all(text[token.start_char : token.end_char] == token.text for token in result.tokens)


def test_structured_candidate_keeps_latin_and_indic_tokens_separate() -> None:
    text = "ಬೆಂಗಳೂರು Metro laptop scheme नहीं"
    result = tokenize_candidate_b(_raw(text), text)

    assert [token.text for token in result.tokens] == ["ಬೆಂಗಳೂರು", "Metro", "laptop", "scheme", "नहीं"]

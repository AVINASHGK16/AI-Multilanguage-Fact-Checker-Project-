from datetime import UTC, datetime

from aiml24.claim_processing.entity_qualifier_extraction import extract_literal_fields
from aiml24.contracts.models import RawInput


def test_extracts_source_linked_fields_without_changing_the_statement() -> None:
    text = "ಕರ್ನಾಟಕ ಸರ್ಕಾರವು 2027ರಲ್ಲಿ ಎಲ್ಲಾ ವಿದ್ಯಾರ್ಥಿಗಳಿಗೆ ₹50,000 ನೀಡುವುದಿಲ್ಲ."
    result = extract_literal_fields(RawInput(text=text, received_at=datetime.now(UTC)))

    assert result.raw_statement == text
    assert [(field.field, field.text) for field in result.fields] == [
        ("actor", "ಕರ್ನಾಟಕ ಸರ್ಕಾರವು"),
        ("year", "2027"),
        ("population", "ಎಲ್ಲಾ ವಿದ್ಯಾರ್ಥಿಗಳಿಗೆ"),
        ("amount", "₹50,000"),
        ("negation", "ನೀಡುವುದಿಲ್ಲ"),
    ]
    assert all(text[field.start_char : field.end_char] == field.text for field in result.fields)


def test_does_not_invent_unmatched_fields() -> None:
    text = "A statement without a configured amount or year."
    result = extract_literal_fields(RawInput(text=text, received_at=datetime.now(UTC)))

    assert result.fields == ()


def test_reconstructs_offsets_for_repeated_matches_and_punctuation_boundaries() -> None:
    text = "(Karnataka government), 2027—₹50,000; not all students; 2027."
    result = extract_literal_fields(RawInput(text=text, received_at=datetime.now(UTC)))

    assert [(field.field, field.text) for field in result.fields] == [
        ("actor", "Karnataka government"),
        ("year", "2027"),
        ("amount", "₹50,000"),
        ("negation", "not"),
        ("population", "all students"),
        ("year", "2027"),
    ]
    assert all(text[field.start_char : field.end_char] == field.text for field in result.fields)

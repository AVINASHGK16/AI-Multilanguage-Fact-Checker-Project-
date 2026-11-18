"""Optional tests using a locally provisioned fastText model; CI does not download it."""

from __future__ import annotations

import os
from datetime import UTC, datetime
from pathlib import Path

import pytest

from aiml24.contracts.models import RawInput
from aiml24.input_understanding.fasttext_adapter import FastTextLanguageIdentifier

MODEL_PATH = os.getenv("AIML24_FASTTEXT_MODEL")
pytestmark = pytest.mark.integration


@pytest.mark.skipif(
    not MODEL_PATH, reason="set AIML24_FASTTEXT_MODEL to run model integration tests"
)
@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("ಕರ್ನಾಟಕ ಸರ್ಕಾರವು ಹೊಸ ಯೋಜನೆಯನ್ನು ಘೋಷಿಸಿದೆ.", "kn"),
        ("दिल्ली सरकार ने नई योजना की घोषणा की।", "hi"),
        ("The government announced a new scheme yesterday.", "en"),
    ],
)
def test_model_predicts_primary_native_script_languages(text: str, expected: str) -> None:
    assert MODEL_PATH is not None
    identifier = FastTextLanguageIdentifier(Path(MODEL_PATH))
    result = identifier.identify(RawInput(text=text, received_at=datetime.now(UTC)))

    assert result.dominant_language == expected

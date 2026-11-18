from datetime import UTC, datetime
from pathlib import Path

import pytest

from aiml24.contracts.models import RawInput, ScriptCode
from aiml24.input_understanding.fasttext_adapter import (
    FastTextLanguageIdentifier,
    ModelArtifactError,
)


class FakeFastTextModel:
    def __init__(self) -> None:
        self.calls: list[tuple[str, int]] = []

    def predict(self, text: str, k: int = 1) -> tuple[list[str], list[float]]:
        self.calls.append((text, k))
        return ["__label__kn", "__label__en", "__label__hi"][:k], [0.82, 0.12, 0.06][:k]


def _raw(text: str) -> RawInput:
    return RawInput(text=text, received_at=datetime.now(UTC))


def test_adapter_preserves_raw_text_reuses_model_and_adds_script_spans(tmp_path: Path) -> None:
    model_path = tmp_path / "lid.176.ftz"
    model_path.write_bytes(b"test artifact")
    model = FakeFastTextModel()
    loads = 0

    def load_model(_: str) -> FakeFastTextModel:
        nonlocal loads
        loads += 1
        return model

    identifier = FastTextLanguageIdentifier(model_path, model_loader=load_model)
    raw = _raw("ನಾನು laptop scheme")
    first = identifier.identify(raw)
    second = identifier.identify(raw, top_k=2)

    assert model.calls == [(raw.text, 3), (raw.text, 2)]
    assert loads == 1
    assert first.input_id == str(raw.input_id)
    assert first.dominant_language == "kn"
    assert [(item.language, item.score) for item in first.candidates] == [
        ("kn", 0.82),
        ("en", 0.12),
        ("hi", 0.06),
    ]
    assert {span.script for span in first.script_spans} == {ScriptCode.KANNADA, ScriptCode.LATIN}
    assert first.is_code_mixed is False
    assert first.code_mixing_status == "suspected"
    assert first.uncertain is True
    assert second.candidates == first.candidates[:2]


def test_adapter_preserves_unexpected_language_labels(tmp_path: Path) -> None:
    model_path = tmp_path / "lid.176.ftz"
    model_path.write_bytes(b"test artifact")

    class UnexpectedModel:
        def predict(self, text: str, k: int = 1) -> tuple[list[str], list[float]]:
            return ["__label__ta"], [0.91]

    result = FastTextLanguageIdentifier(
        model_path, model_loader=lambda _: UnexpectedModel()
    ).identify(_raw("தமிழ் உரை"))

    assert result.dominant_language == "ta"
    assert result.candidates[0].language == "ta"


def test_adapter_handles_missing_and_corrupt_artifacts(tmp_path: Path) -> None:
    missing = FastTextLanguageIdentifier(tmp_path / "missing.ftz", model_loader=FakeFastTextModel)
    with pytest.raises(ModelArtifactError, match="missing"):
        missing.identify(_raw("English text"))

    corrupt_path = tmp_path / "corrupt.ftz"
    corrupt_path.write_bytes(b"not a fastText model")

    def fail_load(_: str) -> FakeFastTextModel:
        raise RuntimeError("bad model")

    corrupt = FastTextLanguageIdentifier(corrupt_path, model_loader=fail_load)
    with pytest.raises(ModelArtifactError, match="could not be loaded"):
        corrupt.identify(_raw("English text"))


def test_adapter_rejects_invalid_candidate_count(tmp_path: Path) -> None:
    model_path = tmp_path / "lid.176.ftz"
    model_path.write_bytes(b"test artifact")
    identifier = FastTextLanguageIdentifier(model_path, model_loader=lambda _: FakeFastTextModel())

    with pytest.raises(ValueError, match="top_k"):
        identifier.identify(_raw("English text"), top_k=0)


def test_adapter_preserves_multiline_raw_input_with_inference_only_representation(
    tmp_path: Path,
) -> None:
    model_path = tmp_path / "lid.176.ftz"
    model_path.write_bytes(b"test artifact")
    model = FakeFastTextModel()
    raw = _raw("ಮೊದಲ ಸಾಲು\r\nsecond line\nಮೂರನೇ ಸಾಲು")
    result = FastTextLanguageIdentifier(model_path, model_loader=lambda _: model).identify(raw)

    assert raw.text == "ಮೊದಲ ಸಾಲು\r\nsecond line\nಮೂರನೇ ಸಾಲು"
    assert model.calls == [("ಮೊದಲ ಸಾಲು second line ಮೂರನೇ ಸಾಲು", 3)]
    assert result.inference_representation == "line_breaks_to_spaces"


def test_latin_only_romanized_indic_is_not_confirmed_as_code_mixed(tmp_path: Path) -> None:
    model_path = tmp_path / "lid.176.ftz"
    model_path.write_bytes(b"test artifact")
    result = FastTextLanguageIdentifier(
        model_path, model_loader=lambda _: FakeFastTextModel()
    ).identify(_raw("Naanu laptop scheme nodide"))

    assert {span.script for span in result.script_spans} == {ScriptCode.LATIN}
    assert result.is_code_mixed is False
    assert result.code_mixing_status == "unknown"


def test_uncertainty_threshold_is_configurable_and_uncalibrated(tmp_path: Path) -> None:
    model_path = tmp_path / "lid.176.ftz"
    model_path.write_bytes(b"test artifact")
    result = FastTextLanguageIdentifier(
        model_path, uncertain_below_score=0.90, model_loader=lambda _: FakeFastTextModel()
    ).identify(_raw("English text"))

    assert result.uncertain is True
    assert result.uncertainty_threshold == 0.90

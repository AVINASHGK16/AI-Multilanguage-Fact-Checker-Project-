"""M1-E3 fastText sentence-level language-identification adapter.

The model artifact is deliberately external to Git and is never downloaded during import,
construction, or test collection. Unicode script spans complement—but do not alter—fastText's
whole-sentence prediction.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter_ns
from typing import Protocol

from aiml24.contracts.models import RawInput
from aiml24.input_understanding.language_identification import ScriptSpan, detect_script_spans

FASTTEXT_LABEL_PREFIX = "__label__"
DEFAULT_MODEL_IDENTIFIER = "fasttext/lid.176.ftz"


class FastTextModel(Protocol):
    """Subset of the fastText Python API used by this adapter."""

    def predict(self, text: str, k: int = 1) -> tuple[Sequence[str], Sequence[float]]: ...


class ModelArtifactError(RuntimeError):
    """The requested model is absent or cannot be loaded as a fastText artifact."""


@dataclass(frozen=True)
class FastTextLanguageCandidate:
    """One sentence-level model label and its raw fastText score."""

    language: str
    score: float


@dataclass(frozen=True)
class FastTextIdentificationResult:
    """Structured sentence-level model output plus independent script evidence."""

    input_id: str
    dominant_language: str | None
    candidates: tuple[FastTextLanguageCandidate, ...]
    script_spans: tuple[ScriptSpan, ...]
    is_code_mixed: bool
    code_mixing_indicators: tuple[str, ...]
    uncertain: bool
    uncertainty_reasons: tuple[str, ...]
    model_identifier: str
    inference_latency_ns: int


ModelLoader = Callable[[str], FastTextModel]


class FastTextLanguageIdentifier:
    """Load one supplied model artifact lazily and reuse it for all calls.

    Scores are retained exactly as returned by fastText. They are ranking scores, not calibrated
    probabilities, and callers must not interpret them as confidence probabilities.
    """

    def __init__(
        self,
        model_path: Path,
        *,
        model_identifier: str = DEFAULT_MODEL_IDENTIFIER,
        uncertain_below_score: float = 0.60,
        model_loader: ModelLoader | None = None,
    ) -> None:
        self._model_path = model_path
        self._model_identifier = model_identifier
        self._uncertain_below_score = uncertain_below_score
        self._model_loader = model_loader or _load_fasttext_model
        self._model: FastTextModel | None = None

    def identify(self, raw_input: RawInput, *, top_k: int = 3) -> FastTextIdentificationResult:
        """Predict the full raw sentence; no normalization or token-level inference occurs."""

        if top_k < 1:
            raise ValueError("top_k must be at least 1")
        started = perf_counter_ns()
        labels, scores = self._get_model().predict(raw_input.text, k=top_k)
        candidates = tuple(
            FastTextLanguageCandidate(_language_from_label(label), float(score))
            for label, score in zip(labels, scores, strict=True)
        )
        spans = detect_script_spans(raw_input.text)
        indicators = _code_mixing_indicators(spans)
        reasons = _uncertainty_reasons(candidates, indicators, self._uncertain_below_score)
        return FastTextIdentificationResult(
            input_id=str(raw_input.input_id),
            dominant_language=candidates[0].language if candidates else None,
            candidates=candidates,
            script_spans=spans,
            is_code_mixed=bool(indicators),
            code_mixing_indicators=indicators,
            uncertain=bool(reasons),
            uncertainty_reasons=reasons,
            model_identifier=self._model_identifier,
            inference_latency_ns=perf_counter_ns() - started,
        )

    def _get_model(self) -> FastTextModel:
        if self._model is None:
            if not self._model_path.is_file():
                raise ModelArtifactError(
                    f"fastText model is missing: {self._model_path}. "
                    "Run scripts/setup_fasttext_model.py."
                )
            try:
                self._model = self._model_loader(str(self._model_path))
            except (OSError, RuntimeError, ValueError) as error:
                raise ModelArtifactError(
                    f"fastText model could not be loaded: {self._model_path}. "
                    "Re-download it with scripts/setup_fasttext_model.py."
                ) from error
        return self._model


def _load_fasttext_model(model_path: str) -> FastTextModel:
    import fasttext  # type: ignore[import-untyped]

    return fasttext.load_model(model_path)  # type: ignore[no-any-return]


def _language_from_label(label: str) -> str:
    return label.removeprefix(FASTTEXT_LABEL_PREFIX)


def _code_mixing_indicators(spans: tuple[ScriptSpan, ...]) -> tuple[str, ...]:
    scripts = {span.script.value for span in spans}
    return (
        (f"multiple Unicode scripts detected: {', '.join(sorted(scripts))}",)
        if len(scripts) > 1
        else ()
    )


def _uncertainty_reasons(
    candidates: tuple[FastTextLanguageCandidate, ...],
    code_mixing_indicators: tuple[str, ...],
    uncertain_below_score: float,
) -> tuple[str, ...]:
    reasons: list[str] = []
    if not candidates:
        reasons.append("fastText returned no language labels")
    elif candidates[0].score < uncertain_below_score:
        reasons.append(
            f"top fastText score {candidates[0].score:.3f} is below the experiment threshold "
            f"{uncertain_below_score:.3f}"
        )
    if code_mixing_indicators:
        reasons.append("sentence-level prediction may obscure code-mixed segments")
    return tuple(reasons)

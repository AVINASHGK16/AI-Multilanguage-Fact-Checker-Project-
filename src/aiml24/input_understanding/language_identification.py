"""Isolated M1-E2 language/script identification experiment candidates.

These candidates deliberately do not update the public language-identification contract.  They
make script detection, ambiguity, and missing-model state observable for comparison only.
"""

from __future__ import annotations

from dataclasses import dataclass
from time import perf_counter_ns
from typing import Final
from unicodedata import category

from aiml24.contracts.models import LanguageCode, RawInput, ScriptCode

_SCRIPT_LIMITS: Final[tuple[tuple[ScriptCode, int, int], ...]] = (
    (ScriptCode.KANNADA, 0x0C80, 0x0CFF),
    (ScriptCode.DEVANAGARI, 0x0900, 0x097F),
    (ScriptCode.LATIN, 0x0041, 0x024F),
)
_SCRIPT_LANGUAGES: Final[dict[ScriptCode, LanguageCode]] = {
    ScriptCode.KANNADA: LanguageCode.KANNADA,
    ScriptCode.DEVANAGARI: LanguageCode.HINDI,
}
_ROMANIZED_INDIC: Final[dict[str, LanguageCode]] = {
    "naanu": LanguageCode.KANNADA,
    "nodide": LanguageCode.KANNADA,
    "maine": LanguageCode.HINDI,
    "padhi": LanguageCode.HINDI,
}


@dataclass(frozen=True)
class ScriptSpan:
    """A contiguous Unicode-script span using zero-based, end-exclusive character offsets."""

    script: ScriptCode
    start_char: int
    end_char: int
    text: str


@dataclass(frozen=True)
class LanguageSpan:
    """A token/span language prediction; ``None`` means deliberately unresolved."""

    start_char: int
    end_char: int
    text: str
    script: ScriptCode
    language: LanguageCode | None
    confidence: float
    uncertain_reason: str | None = None


@dataclass(frozen=True)
class IdentificationExperimentResult:
    candidate: str
    input_id: str
    script_spans: tuple[ScriptSpan, ...]
    language_spans: tuple[LanguageSpan, ...]
    sentence_language: LanguageCode | None
    is_code_mixed: bool
    uncertain: bool
    notes: tuple[str, ...]
    elapsed_ns: int
    available: bool = True


def detect_scripts_candidate_a(raw_input: RawInput) -> IdentificationExperimentResult:
    """Detect Unicode scripts only; it intentionally does not infer Latin-script language."""

    started = perf_counter_ns()
    spans = detect_script_spans(raw_input.text)
    scripts = {span.script for span in spans}
    language_spans = tuple(
        LanguageSpan(
            start_char=span.start_char,
            end_char=span.end_char,
            text=span.text,
            script=span.script,
            language=_SCRIPT_LANGUAGES.get(span.script),
            confidence=1.0 if span.script in _SCRIPT_LANGUAGES else 0.0,
            uncertain_reason=(
                "Latin script identifies a script, not English; no language is assigned."
                if span.script is ScriptCode.LATIN
                else None
            ),
        )
        for span in spans
    )
    sentence_language = _single_non_latin_language(language_spans)
    return IdentificationExperimentResult(
        candidate="A",
        input_id=str(raw_input.input_id),
        script_spans=spans,
        language_spans=language_spans,
        sentence_language=sentence_language,
        is_code_mixed=len(scripts) > 1,
        uncertain=any(span.language is None for span in language_spans),
        notes=("Unicode-script baseline; script and language are reported separately.",),
        elapsed_ns=perf_counter_ns() - started,
    )


def identify_fasttext_candidate_b(
    raw_input: RawInput, model_path: str | None = None
) -> IdentificationExperimentResult:
    """Represent the fastText sentence-level candidate without silently downloading a model.

    A fastText language-ID model is an external artifact.  This experiment records it as
    unavailable until a model path and explicit approval are supplied.
    """

    started = perf_counter_ns()
    spans = detect_script_spans(raw_input.text)
    return IdentificationExperimentResult(
        candidate="B",
        input_id=str(raw_input.input_id),
        script_spans=spans,
        language_spans=(),
        sentence_language=None,
        is_code_mixed=len({span.script for span in spans}) > 1,
        uncertain=True,
        notes=(
            "fastText sentence-level prediction not run: no approved model artifact is available.",
            f"Requested model path: {model_path or 'not supplied'}.",
        ),
        elapsed_ns=perf_counter_ns() - started,
        available=False,
    )


def identify_script_aware_candidate_c(raw_input: RawInput) -> IdentificationExperimentResult:
    """Classify Kannada/Hindi scripts and a tiny explicit romanized-Indic lexicon by token."""

    started = perf_counter_ns()
    scripts = detect_script_spans(raw_input.text)
    language_spans: list[LanguageSpan] = []
    for script_span in scripts:
        for start, end in _word_offsets(script_span.text, script_span.start_char):
            text = raw_input.text[start:end]
            if script_span.script in _SCRIPT_LANGUAGES:
                language_spans.append(
                    LanguageSpan(
                        start,
                        end,
                        text,
                        script_span.script,
                        _SCRIPT_LANGUAGES[script_span.script],
                        1.0,
                    )
                )
            elif script_span.script is ScriptCode.LATIN:
                language = _ROMANIZED_INDIC.get(text.casefold())
                language_spans.append(
                    LanguageSpan(
                        start,
                        end,
                        text,
                        script_span.script,
                        language,
                        0.90 if language else 0.0,
                        None if language else "Latin token is not assumed to be English.",
                    )
                )
    predicted = {span.language for span in language_spans if span.language is not None}
    return IdentificationExperimentResult(
        candidate="C",
        input_id=str(raw_input.input_id),
        script_spans=scripts,
        language_spans=tuple(language_spans),
        sentence_language=next(iter(predicted)) if len(predicted) == 1 else None,
        is_code_mixed=len(predicted) > 1 or len({span.script for span in scripts}) > 1,
        uncertain=any(span.language is None for span in language_spans),
        notes=(
            "Script-aware token baseline; the romanized vocabulary is intentionally tiny and not "
            "a model.",
        ),
        elapsed_ns=perf_counter_ns() - started,
    )


def detect_script_spans(text: str) -> tuple[ScriptSpan, ...]:
    """Return Unicode-script spans without inferring a language from Latin text."""
    spans: list[ScriptSpan] = []
    start: int | None = None
    current: ScriptCode | None = None
    for index, character in enumerate(text):
        script = _script_for(character)
        if script is None:
            if start is not None and current is not None:
                spans.append(ScriptSpan(current, start, index, text[start:index]))
            start, current = None, None
        elif script != current:
            if start is not None and current is not None:
                spans.append(ScriptSpan(current, start, index, text[start:index]))
            start, current = index, script
    if start is not None and current is not None:
        spans.append(ScriptSpan(current, start, len(text), text[start:]))
    return tuple(spans)


def _script_for(character: str) -> ScriptCode | None:
    codepoint = ord(character)
    for script, lower, upper in _SCRIPT_LIMITS:
        if lower <= codepoint <= upper:
            return script
    return None


def _word_offsets(text: str, offset: int) -> tuple[tuple[int, int], ...]:
    offsets: list[tuple[int, int]] = []
    start: int | None = None
    for index, character in enumerate(text):
        if character.isalpha() or category(character).startswith("M") or character == "'":
            start = index if start is None else start
        elif start is not None:
            offsets.append((offset + start, offset + index))
            start = None
    if start is not None:
        offsets.append((offset + start, offset + len(text)))
    return tuple(offsets)


def _single_non_latin_language(spans: tuple[LanguageSpan, ...]) -> LanguageCode | None:
    languages = {span.language for span in spans if span.language is not None}
    return next(iter(languages)) if len(languages) == 1 and len(languages) == len(spans) else None

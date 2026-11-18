"""Isolated, non-production normalization candidates for experiment M1-E1."""

from __future__ import annotations

from dataclasses import dataclass
from difflib import SequenceMatcher
from time import perf_counter_ns
from typing import Final
from unicodedata import normalize

from indicnlp.normalize.indic_normalize import IndicNormalizerFactory  # type: ignore[import-untyped]

from aiml24.contracts.models import LanguageCode, NormalizedInput, RawInput

_INDIC_LANGUAGE_CODES: Final[set[LanguageCode]] = {LanguageCode.HINDI, LanguageCode.KANNADA}
_SCRIPT_RANGES: Final[dict[LanguageCode, tuple[int, int]]] = {
    LanguageCode.HINDI: (0x0900, 0x097F),
    LanguageCode.KANNADA: (0x0C80, 0x0CFF),
}


@dataclass(frozen=True)
class TransformationRecord:
    """One declared transformation attempt; unchanged attempts remain visible."""

    operation: str
    changed: bool
    details: str
    affected_character_count: int


@dataclass(frozen=True)
class NormalizationExperimentResult:
    """Candidate output and observation metadata; this is not a production contract."""

    candidate: str
    normalized: NormalizedInput
    records: tuple[TransformationRecord, ...]
    elapsed_ns: int
    supported: bool
    unsupported_reason: str | None = None


def normalize_candidate_a(raw_input: RawInput) -> NormalizationExperimentResult:
    """Apply NFC plus minimal whitespace canonicalization without changing raw input."""

    started = perf_counter_ns()
    nfc_text = normalize("NFC", raw_input.text)
    nfc_changed = nfc_text != raw_input.text
    whitespace_text = nfc_text.replace("\r\n", "\n").replace("\r", "\n").replace("\u00a0", " ")
    whitespace_changed = whitespace_text != nfc_text
    records = (
        _record("unicode_nfc", raw_input.text, nfc_text, "Canonical Unicode composition."),
        _record(
            "conservative_whitespace",
            nfc_text,
            whitespace_text,
            "Only CR/CRLF line endings and non-breaking spaces are canonicalized; "
            "whitespace is not collapsed.",
        ),
    )
    return _result(
        candidate="A",
        raw_input=raw_input,
        text=whitespace_text,
        records=records,
        elapsed_ns=perf_counter_ns() - started,
        extra_steps=[
            f"unicode_nfc: changed={nfc_changed}",
            f"conservative_whitespace: changed={whitespace_changed}",
        ],
        supported=True,
    )


def normalize_candidate_b(
    raw_input: RawInput, language: LanguageCode
) -> NormalizationExperimentResult:
    """Apply candidate A, then Indic NLP only to matching Hindi or Kannada script spans."""

    baseline = normalize_candidate_a(raw_input)
    started = perf_counter_ns()
    if language not in _INDIC_LANGUAGE_CODES:
        record = TransformationRecord(
            operation="indic_nlp_library",
            changed=False,
            details=(
                f"Not applied: declared language '{language.value}' is outside the "
                "experiment's Indic scope."
            ),
            affected_character_count=0,
        )
        return _result(
            candidate="B",
            raw_input=raw_input,
            text=baseline.normalized.normalized_text,
            records=baseline.records + (record,),
            elapsed_ns=baseline.elapsed_ns + perf_counter_ns() - started,
            extra_steps=baseline.normalized.normalization_steps
            + ["indic_nlp_library: not_applied"],
            supported=False,
            unsupported_reason=(
                f"Indic NLP normalization is not applied for declared language '{language.value}'."
            ),
        )

    indic_text, span_count = _normalize_script_spans(baseline.normalized.normalized_text, language)
    record = _record(
        "indic_nlp_library",
        baseline.normalized.normalized_text,
        indic_text,
        f"Applied only to {span_count} matching {language.value} script span(s); "
        "other scripts were preserved.",
    )
    return _result(
        candidate="B",
        raw_input=raw_input,
        text=indic_text,
        records=baseline.records + (record,),
        elapsed_ns=baseline.elapsed_ns + perf_counter_ns() - started,
        extra_steps=baseline.normalized.normalization_steps
        + [f"indic_nlp_library: changed={record.changed}"],
        supported=True,
    )


def _normalize_script_spans(text: str, language: LanguageCode) -> tuple[str, int]:
    lower, upper = _SCRIPT_RANGES[language]
    normalizer = IndicNormalizerFactory().get_normalizer(language.value)
    parts: list[str] = []
    position = 0
    span_count = 0
    while position < len(text):
        is_target = lower <= ord(text[position]) <= upper
        end = position + 1
        while end < len(text) and (lower <= ord(text[end]) <= upper) == is_target:
            end += 1
        span = text[position:end]
        parts.append(normalizer.normalize(span) if is_target else span)
        if is_target:
            span_count += 1
        position = end
    return "".join(parts), span_count


def _record(operation: str, before: str, after: str, details: str) -> TransformationRecord:
    return TransformationRecord(
        operation=operation,
        changed=before != after,
        details=details,
        affected_character_count=_changed_character_count(before, after),
    )


def _changed_character_count(before: str, after: str) -> int:
    """Count changed spans without treating later index shifts as independent changes."""

    return sum(
        max(before_end - before_start, after_end - after_start)
        for tag, before_start, before_end, after_start, after_end in SequenceMatcher(
            a=before, b=after, autojunk=False
        ).get_opcodes()
        if tag != "equal"
    )


def _result(
    candidate: str,
    raw_input: RawInput,
    text: str,
    records: tuple[TransformationRecord, ...],
    elapsed_ns: int,
    extra_steps: list[str],
    supported: bool,
    unsupported_reason: str | None = None,
) -> NormalizationExperimentResult:
    return NormalizationExperimentResult(
        candidate=candidate,
        normalized=NormalizedInput(
            input_id=raw_input.input_id,
            raw_text=raw_input.text,
            normalized_text=text,
            normalization_steps=extra_steps,
        ),
        records=records,
        elapsed_ns=elapsed_ns,
        supported=supported,
        unsupported_reason=unsupported_reason,
    )

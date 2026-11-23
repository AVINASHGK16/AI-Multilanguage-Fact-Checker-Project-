"""Admission-aware local lexical provider for M3-E2 source records.

The provider consumes a deliberately small JSON manifest.  It never upgrades a
record's admission state: records must carry the complete, human-reviewed
admission metadata before they are candidates for retrieval.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from aiml24.contracts.models import LanguageCode, RawInput
from aiml24.evidence_evaluation.assessment import (
    CandidatePassage,
    SourceProvenanceStatus,
    SourceRecord,
)
from aiml24.input_understanding.tokenization import tokenize_candidate_b
from aiml24.orchestration.synchronous import RetrievalBatch, RetrievalMode


@dataclass(frozen=True)
class M3E2RealSourceProvider:
    """Retrieve only records that satisfy the existing M3-E2 admission boundary."""

    manifest_path: Path
    mode: RetrievalMode = RetrievalMode.REAL_SOURCE

    def retrieve_candidates(self, original_claim: str) -> RetrievalBatch:
        if not self.manifest_path.is_file():
            return RetrievalBatch(
                self.mode, None, (), False, ("Configured M3-E2 corpus manifest is unavailable.",)
            )
        try:
            payload = json.loads(self.manifest_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return RetrievalBatch(
                self.mode, None, (), False, ("Configured M3-E2 corpus manifest cannot be read.",)
            )
        records = payload.get("passages", [])
        admitted = tuple(_candidate(record) for record in records if _admitted(record))
        if not admitted:
            return RetrievalBatch(
                self.mode,
                payload.get("corpus_id"),
                (),
                False,
                ("No independently admitted real-source corpus is available.",),
            )
        ranked = _rank(original_claim, admitted)
        return RetrievalBatch(self.mode, payload.get("corpus_id"), ranked, True)


def _admitted(record: object) -> bool:
    if not isinstance(record, dict):
        return False
    return (
        record.get("admission_status") == "admitted"
        and record.get("provenance_verified") is True
        and record.get("review_decision") == "approved"
        and record.get("review_independence") in {"independent_reviewer", "repository_maintainer"}
        and isinstance(record.get("reviewer"), str)
        and bool(record["reviewer"].strip())
        and record.get("withdrawal_status") in {None, "active"}
        and record.get("superseded") is not True
    )


def _candidate(record: dict[str, object]) -> CandidatePassage:
    excerpt = str(record["excerpt"])
    published_raw = record.get("published_at")
    published_at = (
        datetime.fromisoformat(str(published_raw).replace("Z", "+00:00")) if published_raw else None
    )
    language = _language(str(record.get("language", "und")))
    return CandidatePassage(
        passage_id=str(record["passage_id"]),
        excerpt=excerpt,
        source=SourceRecord(
            source_identifier=str(record["url"]),
            publisher=str(record["publisher"]),
            provenance_status=SourceProvenanceStatus.ADMITTED_VERIFIED,
            recorded_excerpt=str(record.get("recorded_excerpt", excerpt)),
            published_at=published_at,
            timezone_ambiguous=bool(record.get("timezone_ambiguous", False)),
            potentially_outdated=bool(record.get("potentially_outdated", False)),
        ),
        retrieval_method="BM25",
        retrieval_score=0.0,
        language=language,
    )


def _rank(query: str, candidates: tuple[CandidatePassage, ...]) -> tuple[CandidatePassage, ...]:
    query_tokens = _tokens(query)
    if not query_tokens:
        return ()
    docs = [_tokens(item.excerpt) for item in candidates]
    average_length = sum(map(len, docs)) / len(docs)
    scored: list[tuple[float, CandidatePassage]] = []
    for candidate, tokens in zip(candidates, docs, strict=True):
        score = sum(
            math.log(
                (len(docs) - sum(token in doc for doc in docs) + 0.5)
                / (sum(token in doc for doc in docs) + 0.5)
                + 1
            )
            * (
                (tokens.count(token) * 2.5)
                / (tokens.count(token) + 1.5 * (1 - 0.75 + 0.75 * len(tokens) / average_length))
            )
            for token in query_tokens
            if token in tokens
        )
        if score > 0:
            scored.append((score, candidate))
    return tuple(
        CandidatePassage(
            item.passage_id, item.excerpt, item.source, item.retrieval_method, score, item.language
        )
        for score, item in sorted(scored, key=lambda pair: (-pair[0], pair[1].passage_id))[:3]
    )


def _tokens(text: str) -> list[str]:
    raw = RawInput(text=text, received_at=datetime.now().astimezone())
    return [
        token.text.casefold()
        for token in tokenize_candidate_b(raw, text).tokens
        if token.kind != "punct"
    ]


def _language(value: str) -> LanguageCode:
    try:
        return LanguageCode(value)
    except ValueError:
        return LanguageCode.UNKNOWN

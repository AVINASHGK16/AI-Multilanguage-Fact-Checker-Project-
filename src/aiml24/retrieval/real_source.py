"""Admission-aware local lexical provider for M3-E2 source records.

The provider consumes a deliberately small JSON manifest.  It never upgrades a
record's admission state: records must carry the complete, human-reviewed
admission metadata before they are candidates for retrieval.
"""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass, replace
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
    mode = RetrievalMode.REAL_SOURCE
    capture_root: Path | None = None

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
        if not isinstance(payload, dict) or not isinstance(payload.get("passages"), list):
            return RetrievalBatch(self.mode, None, (), False, ("Invalid corpus manifest.",))
        records = payload["passages"]
        root = self.capture_root or self.manifest_path.parent
        try:
            admitted = tuple(
                replace(
                    candidate, source=replace(candidate.source, manifest_path=self.manifest_path)
                )
                for record in records
                if _admitted(record)
                and (candidate := _validated_candidate(record, root)) is not None
            )
        except (TypeError, ValueError):
            return RetrievalBatch(self.mode, None, (), False, ("Invalid corpus manifest.",))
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
        and record.get("reuse_review_status")
        in {"approved_for_attributed_retrieval", "approved_for_attributed_historical_retrieval"}
        and record.get("review_independence") in {"independent_reviewer", "repository_maintainer"}
        and isinstance(record.get("reviewed_by"), str)
        and bool(record["reviewed_by"].strip())
        and isinstance(record.get("reviewed_at"), str)
        and _valid_review_time(record["reviewed_at"])
        and record.get("withdrawal_status") == "active_at_review"
        and record.get("published_time_status") == "human_confirmed"
        and record.get("superseded") is not True
    )


def _valid_review_time(value: str) -> bool:
    try:
        reviewed_at = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return reviewed_at.tzinfo is not None and reviewed_at.utcoffset() is not None
    except ValueError:
        return False


def _validated_candidate(record: dict[str, object], root: Path) -> CandidatePassage | None:
    snapshot = record.get("snapshot_ref")
    digest = record.get("content_sha256")
    excerpt = record.get("excerpt")
    if not all(
        isinstance(record.get(key), str) and str(record[key]).strip()
        for key in ("document_id", "title", "passage_id", "url", "publisher")
    ):
        return None
    if not all(isinstance(value, str) and value for value in (snapshot, digest, excerpt)):
        return None
    assert isinstance(snapshot, str) and isinstance(digest, str) and isinstance(excerpt, str)
    path = (root / snapshot).resolve()
    if not path.is_relative_to(root.resolve()) or not path.is_file():
        return None
    try:
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != digest or excerpt not in data.decode("utf-8"):
            return None
        return _candidate(record, root)
    except (OSError, UnicodeError, KeyError, ValueError, TypeError):
        return None


def _candidate(record: dict[str, object], root: Path) -> CandidatePassage:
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
            recorded_excerpt=excerpt,
            published_at=published_at,
            timezone_ambiguous=bool(record.get("timezone_ambiguous", False)),
            potentially_outdated=record.get("temporal_relevance_status")
            in {"historical_deadline_passed", "historical_only", "applicability_unknown"},
            temporal_notice=(
                "The application deadline in this release was superseded; "
                "do not use it as current guidance."
                if record.get("temporal_relevance_status") == "historical_deadline_passed"
                else "This source is historical or its current applicability is unconfirmed."
                if record.get("temporal_relevance_status")
                in {"historical_only", "applicability_unknown"}
                else None
            ),
            document_id=str(record["document_id"]),
            title=str(record["title"]),
            capture_ref=str(record["snapshot_ref"]),
            capture_sha256=str(record["content_sha256"]),
            parent_excerpt_id=str(record["passage_id"]),
            parent_excerpt_sha256=hashlib.sha256(excerpt.encode("utf-8")).hexdigest(),
            capture_root=root,
        ),
        retrieval_method="BM25",
        retrieval_score=0.0,
        language=language,
        start_char=0,
        end_char=len(excerpt),
        excerpt_sha256=hashlib.sha256(excerpt.encode("utf-8")).hexdigest(),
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
        replace(item, retrieval_score=score)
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

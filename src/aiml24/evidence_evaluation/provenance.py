"""Recheck local admission, retained capture and exact evidence coordinates."""

from __future__ import annotations

import hashlib
import json
import re
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from aiml24.evidence_evaluation.assessment import CandidatePassage


def verify_provenance(candidate: CandidatePassage) -> tuple[bool, str]:
    """Verify against the configured source manifest; hashes do not establish truth."""
    from aiml24.retrieval.passage_index import Document, PassageIndex
    from aiml24.retrieval.real_source import _admitted, _validated_candidate

    source = candidate.source
    if source.manifest_path is None or source.capture_root is None or not source.parent_excerpt_id:
        return False, "source admission record or local capture configuration is missing"
    try:
        payload = json.loads(source.manifest_path.read_text(encoding="utf-8"))
        matches = [
            row
            for row in payload["passages"]
            if isinstance(row, dict) and row.get("passage_id") == source.parent_excerpt_id
        ]
        if len(matches) != 1 or not _admitted(matches[0]):
            return False, "source admission record is missing, ambiguous, or not admitted"
        row = matches[0]
        parent = _validated_candidate(row, source.capture_root)
        if parent is None:
            return False, "retained capture hash or excerpt verification failed"
        expected = parent.source
        if (
            source.document_id != expected.document_id
            or source.title != expected.title
            or source.capture_ref != expected.capture_ref
            or source.capture_sha256 != expected.capture_sha256
            or source.parent_excerpt_sha256 != expected.parent_excerpt_sha256
            or source.source_identifier != expected.source_identifier
            or source.publisher != expected.publisher
            or source.published_at != expected.published_at
            or source.timezone_ambiguous != expected.timezone_ambiguous
            or source.potentially_outdated != expected.potentially_outdated
            or source.temporal_notice != expected.temporal_notice
            or source.provenance_status != expected.provenance_status
            or candidate.language != parent.language
        ):
            return False, "source identity or recorded metadata does not match the admission record"
        if candidate.start_char is None or candidate.end_char is None:
            return False, "retained-excerpt coordinates are missing"
        if not 0 <= candidate.start_char < candidate.end_char <= len(parent.excerpt):
            return False, "retained-excerpt coordinates are invalid"
        if parent.excerpt[candidate.start_char : candidate.end_char] != candidate.excerpt:
            return False, "evidence text does not match retained-excerpt coordinates"
        if (
            candidate.excerpt_sha256
            != hashlib.sha256(candidate.excerpt.encode("utf-8")).hexdigest()
        ):
            return False, "evidence window hash does not match"
        if candidate.parent_passage_id not in {None, source.parent_excerpt_id}:
            return False, "parent excerpt identity does not match"
        if candidate.parent_passage_id is None and (
            candidate.passage_id != source.parent_excerpt_id
            or candidate.start_char != 0
            or candidate.end_char != len(parent.excerpt)
        ):
            return False, "whole-excerpt identity or coordinates do not match"
        if candidate.parent_passage_id is not None:
            document = Document(
                source.parent_excerpt_id,
                parent.excerpt,
                source.source_identifier,
                source.publisher,
                source.title or "",
                parent.language.value,
                None,
                "admitted",
            )
            paragraphs = PassageIndex.build("provenance", (document,)).passages
            valid_identity = False
            for paragraph in paragraphs:
                relative_start = candidate.start_char - paragraph.start_char
                relative_end = candidate.end_char - paragraph.start_char
                if not 0 <= relative_start < relative_end <= len(paragraph.text):
                    continue
                suffix = f"{relative_start}:{relative_end}"
                valid_identity = candidate.passage_id in {
                    paragraph.passage_id if suffix == f"0:{len(paragraph.text)}" else "",
                    f"{paragraph.passage_id}/w{suffix}",
                } or bool(
                    re.fullmatch(
                        re.escape(paragraph.passage_id) + r"/o\d+:" + re.escape(suffix),
                        candidate.passage_id,
                    )
                )
                if valid_identity:
                    break
            if not valid_identity:
                return False, "evidence window identity does not match its source coordinates"
        return True, "capture, admitted record and retained-excerpt coordinates verified"
    except (OSError, KeyError, ValueError, TypeError, UnicodeError):
        return False, "source admission record or retained capture is unavailable or invalid"

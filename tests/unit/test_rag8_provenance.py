import hashlib
import json
import re
from dataclasses import replace
from pathlib import Path

import pytest

from aiml24.claim_processing.intake import acknowledge_explicit_claim
from aiml24.evidence_evaluation.assessment import assess_evidence
from aiml24.evidence_evaluation.nli import NLIRequest, NLIResponse
from aiml24.orchestration.synchronous import (
    RetrievalBatch,
    RetrievalMode,
    SynchronousClaimCoordinator,
)
from aiml24.retrieval.hybrid_provider import PIBHybridProvider
from aiml24.retrieval.passage_index import Document, PassageIndex
from aiml24.retrieval.real_source import M3E2RealSourceProvider
from aiml24.retrieval.window_experiment import overlapping_windows


class TestEncoder:
    __test__ = False

    def fits_passage(self, text: str) -> bool:
        return len(text) <= 24

    def encode(self, text: str) -> tuple[float, ...]:
        return (1.0,) + (0.0,) * 383


def source(
    tmp_path: Path,
    text: str = "The Ministry announced student assistance of ₹5000 for eligible applicants.",
) -> tuple[Path, Path]:
    fixtures = Path(__file__).parents[1] / "fixtures"
    data = json.loads((fixtures / "m3_e2_test_only_admitted.json").read_text(encoding="utf-8"))
    row = data["passages"][0]
    row["excerpt"] = text
    row["content_sha256"] = hashlib.sha256(text.encode("utf-8")).hexdigest()
    capture = tmp_path / row["snapshot_ref"]
    capture.write_text(text, encoding="utf-8")
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return manifest, capture


@pytest.mark.parametrize("text", ["ಕರ್ನಾಟಕ ವಿದ್ಯಾರ್ಥಿಗಳಿಗೆ ಸಹಾಯ. " * 5, "छात्रों को सहायता मिलेगी। " * 5])
def test_unicode_windows_have_verifiable_parent_coordinates(tmp_path: Path, text: str) -> None:
    manifest, _ = source(tmp_path, text)
    result = PIBHybridProvider(manifest, tmp_path, TestEncoder()).retrieve_candidates("student")
    assert result.candidates
    for item in result.candidates:
        check = assess_evidence("claim", item)
        assert check.provenance_verification == "verified"
        assert text[item.start_char : item.end_char] == item.excerpt
        assert item.source.document_id == "test-only-document-001"


def test_tampering_or_missing_lineage_fails_closed(tmp_path: Path) -> None:
    manifest, capture = source(tmp_path)
    item = M3E2RealSourceProvider(manifest).retrieve_candidates("student").candidates[0]
    assert assess_evidence("claim", item).provenance_verification == "verified"
    corruptions = (
        replace(item, excerpt="altered"),
        replace(
            item,
            excerpt="altered",
            excerpt_sha256=hashlib.sha256(b"altered").hexdigest(),
            source=replace(item.source, recorded_excerpt="altered"),
        ),
        replace(item, start_char=1),
        replace(item, excerpt_sha256="invalid"),
        replace(item, parent_passage_id="wrong-parent"),
        replace(item, source=replace(item.source, document_id="wrong")),
        replace(item, source=replace(item.source, capture_sha256=None)),
        replace(item, source=replace(item.source, manifest_path=None)),
    )
    for bad in corruptions:
        assert assess_evidence("claim", bad).readiness == "excluded"
    capture.write_text("tampered", encoding="utf-8")
    assert assess_evidence("claim", item).readiness == "excluded"


def test_pending_and_outdated_remain_blocked(tmp_path: Path) -> None:
    manifest, _ = source(tmp_path)
    data = json.loads(manifest.read_text(encoding="utf-8"))
    data["passages"][0]["admission_status"] = "pending_human_review"
    manifest.write_text(json.dumps(data), encoding="utf-8")
    assert not M3E2RealSourceProvider(manifest).retrieve_candidates("student").corpus_ready
    data["passages"][0]["admission_status"] = "admitted"
    data["passages"][0]["temporal_relevance_status"] = "historical_deadline_passed"
    manifest.write_text(json.dumps(data), encoding="utf-8")
    item = M3E2RealSourceProvider(manifest).retrieve_candidates("student").candidates[0]
    check = assess_evidence("claim", item)
    assert check.provenance_verification == "verified"
    assert check.readiness == "needs_review"


def test_malformed_admission_state_fails_closed(tmp_path: Path) -> None:
    manifest, _ = source(tmp_path)
    data = json.loads(manifest.read_text(encoding="utf-8"))
    data["passages"][0]["review_independence"] = []
    manifest.write_text(json.dumps(data), encoding="utf-8")
    batch = M3E2RealSourceProvider(manifest).retrieve_candidates("student")
    assert not batch.corpus_ready
    assert batch.candidates == ()
    assert "Invalid corpus manifest" in batch.blocking_reasons[0]


def test_tampered_window_never_reaches_nli(tmp_path: Path) -> None:
    manifest, _ = source(tmp_path)
    item = M3E2RealSourceProvider(manifest).retrieve_candidates("student").candidates[0]

    class Provider:
        mode = RetrievalMode.REAL_SOURCE

        def retrieve_candidates(self, original_claim: str) -> RetrievalBatch:
            return RetrievalBatch(self.mode, "test-only", (replace(item, end_char=3),), True)

    class NLI:
        def infer(self, request: NLIRequest) -> NLIResponse:
            raise AssertionError("Invalid evidence must not reach NLI")

    result = SynchronousClaimCoordinator(
        real_source_provider=Provider(), nli_adapter=NLI()
    ).process(acknowledge_explicit_claim("student"), RetrievalMode.REAL_SOURCE)
    assert result.processing_status == "evidence_not_eligible"
    assert result.evidence_assessments[0].provenance_verification == "failed"


def test_overlapping_window_identity_is_checked_against_source(tmp_path: Path) -> None:
    manifest, _ = source(tmp_path)
    parent = M3E2RealSourceProvider(manifest).retrieve_candidates("student").candidates[0]
    document = Document(
        parent.passage_id,
        parent.excerpt,
        parent.source.source_identifier,
        parent.source.publisher,
        parent.source.title or "",
        "en",
        None,
        "test-only",
    )
    index = PassageIndex.build("test", (document,))

    def offsets(text: str) -> list[tuple[int, int]]:
        return [match.span() for match in re.finditer(r"\S+", text)]

    window = overlapping_windows(index, lambda text: len(offsets(text)) <= 5, offsets, 2).passages[
        1
    ]
    candidate = replace(
        parent,
        passage_id=window.passage_id,
        parent_passage_id=parent.passage_id,
        excerpt=window.text,
        start_char=window.start_char,
        end_char=window.end_char,
        excerpt_sha256=window.text_sha256,
        source=replace(parent.source, recorded_excerpt=window.text),
    )
    assert assess_evidence("claim", candidate).provenance_verification == "verified"
    assert (
        assess_evidence("claim", replace(candidate, passage_id="invented-window")).readiness
        == "excluded"
    )

import hashlib
import re
from datetime import UTC, datetime

import pytest

from aiml24.claim_processing.intake import acknowledge_explicit_claim
from aiml24.evidence_evaluation.assessment import (
    CandidatePassage,
    SourceProvenanceStatus,
    SourceRecord,
)
from aiml24.evidence_evaluation.nli import NLIInferenceStatus, NLIRelation, NLIRequest, NLIResponse
from aiml24.orchestration.synchronous import (
    RetrievalBatch,
    RetrievalMode,
    SynchronousClaimCoordinator,
)
from aiml24.retrieval.passage_index import Document, PassageIndex
from aiml24.retrieval.window_experiment import overlapping_windows


def offsets(text: str) -> list[tuple[int, int]]:
    return [match.span() for match in re.finditer(r"\S+", text)]


def test_overlap_preserves_source_offsets_and_boundary_context() -> None:
    text = "zero one two three four five six seven eight nine ten eleven"
    doc = Document("d", text, "synthetic://d", "test", "test", "en", None, "synthetic", "hash")
    index = PassageIndex.build("test", (doc,))

    def fits(value: str) -> bool:
        return len(offsets(value)) <= 5

    plain = overlapping_windows(index, fits, offsets, 0)
    overlap = overlapping_windows(index, fits, offsets, 2)
    assert not any("four five" in p.text for p in plain.passages)
    assert any("four five" in p.text for p in overlap.passages)
    for passage in overlap.passages:
        assert passage.document.document_id == "d"
        assert passage.document.capture_sha256 == "hash"
        assert passage.document.text[passage.start_char : passage.end_char] == passage.text
        assert passage.text_sha256 == hashlib.sha256(passage.text.encode()).hexdigest()
        assert passage.parent_passage_id == index.passages[0].passage_id


def test_overlap_must_progress() -> None:
    doc = Document("d", "one two three", "synthetic://d", "test", "test", "en", None, "synthetic")
    index = PassageIndex.build("test", (doc,))
    with pytest.raises(ValueError, match="progress"):
        overlapping_windows(index, lambda s: len(offsets(s)) <= 2, offsets, 9)


def test_test_only_overlap_handoff_uses_exact_attributed_slice(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "aiml24.evidence_evaluation.provenance.verify_provenance",
        lambda candidate: (True, "test-only stub"),
    )
    from aiml24.orchestration.relevance import RelevanceStatus

    monkeypatch.setattr(
        "aiml24.orchestration.synchronous.assess_relevance",
        lambda *args: RelevanceStatus.RELEVANT_CANDIDATE,
    )
    text = "zero one two three four five six seven eight nine"
    doc = Document("test-only", text, "test://source", "test", "test", "en", None, "test-only")
    index = PassageIndex.build("test", (doc,))
    window = overlapping_windows(index, lambda s: len(offsets(s)) <= 5, offsets, 2).passages[1]
    source = SourceRecord(
        "test://source",
        "test-only",
        SourceProvenanceStatus.ADMITTED_VERIFIED,
        window.text,
        datetime(2026, 1, 1, tzinfo=UTC),
    )
    candidate = CandidatePassage(window.passage_id, window.text, source, "test", 1.0)

    class Provider:
        mode = RetrievalMode.REAL_SOURCE

        def retrieve_candidates(self, original_claim: str) -> RetrievalBatch:
            return RetrievalBatch(self.mode, "test-only", (candidate,), True)

    class Recorder:
        request: NLIRequest | None = None

        def infer(self, request: NLIRequest) -> NLIResponse:
            self.request = request
            return NLIResponse(
                NLIRelation.NEUTRAL, {}, "test-only", "test", NLIInferenceStatus.COMPLETED
            )

    model = Recorder()
    result = SynchronousClaimCoordinator(
        real_source_provider=Provider(), nli_adapter=model
    ).process(acknowledge_explicit_claim("four five"), RetrievalMode.REAL_SOURCE)
    assert result.evidence_assessments[0].integrity_status == "verified"
    assert candidate.source.source_identifier == doc.source_identifier
    assert (
        model.request is not None
        and model.request.exact_evidence_passage == text[window.start_char : window.end_char]
    )

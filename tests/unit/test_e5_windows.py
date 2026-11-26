import hashlib
import json
from pathlib import Path

import pytest

from aiml24.evidence_evaluation.assessment import assess_evidence
from aiml24.retrieval.hybrid_provider import PIBHybridProvider
from aiml24.retrieval.passage_index import Document, PassageIndex, bounded_windows
from aiml24.retrieval.semantic import SemanticIndex


class SmallWindowEncoder:
    def fits_passage(self, text: str) -> bool:
        return len(text) <= 24

    def encode(self, text: str) -> tuple[float, ...]:
        return (1.0,) + (0.0,) * 383


@pytest.mark.parametrize(
    "text", ["ಬೆಂಗಳೂರು ವಿದ್ಯಾರ್ಥಿಗಳಿಗೆ ಸಹಾಯ. ", "छात्रों को सहायता मिलेगी। ", "Students receive ₹5000. "]
)
def test_windows_preserve_unicode_offsets_and_hash(text: str) -> None:
    content = text * 8
    doc = Document("doc", content, "synthetic://doc", "test", "test", "und", None, "synthetic")
    parent = PassageIndex.build("test", (doc,))
    windows = bounded_windows(parent, lambda value: len(value) <= 24)
    assert "".join(p.text for p in windows.passages) == parent.passages[0].text
    for window in windows.passages:
        assert window.parent_passage_id == parent.passages[0].passage_id
        assert doc.text[window.start_char : window.end_char] == window.text
        assert hashlib.sha256(window.text.encode()).hexdigest() == window.text_sha256
    assert windows == bounded_windows(parent, lambda value: len(value) <= 24)


def test_provider_assesses_exact_window_from_admitted_parent(tmp_path: Path) -> None:
    fixtures = Path(__file__).parents[1] / "fixtures"
    payload = json.loads((fixtures / "m3_e2_test_only_admitted.json").read_text(encoding="utf-8"))
    row = payload["passages"][0]
    capture = (fixtures / row["snapshot_ref"]).read_bytes()
    (tmp_path / row["snapshot_ref"]).write_bytes(capture)
    manifest = tmp_path / "corpus.json"
    manifest.write_text(json.dumps(payload), encoding="utf-8")
    result = PIBHybridProvider(
        manifest, tmp_path, SmallWindowEncoder(), top_k=3
    ).retrieve_candidates("student assistance")
    assert result.corpus_ready and result.candidates
    for candidate in result.candidates:
        assert candidate.parent_passage_id == row["passage_id"]
        assert row["excerpt"][candidate.start_char : candidate.end_char] == candidate.excerpt
        assert assess_evidence("claim", candidate).integrity_status == "verified"
    (tmp_path / row["snapshot_ref"]).write_text("tampered", encoding="utf-8")
    assert (
        not PIBHybridProvider(manifest, tmp_path, SmallWindowEncoder())
        .retrieve_candidates("student")
        .corpus_ready
    )


def test_windows_never_cross_documents_and_impossible_limit_fails() -> None:
    docs = tuple(
        Document(key, value * 20, "synthetic://" + key, "test", "test", "en", None, "synthetic")
        for key, value in (("a", "hello "), ("b", "world "))
    )
    index = PassageIndex.build("test", docs)
    windows = bounded_windows(index, lambda value: len(value) <= 10)
    assert {window.document.document_id for window in windows.passages} == {"a", "b"}
    assert all(
        window.document.text[window.start_char : window.end_char] == window.text
        for window in windows.passages
    )
    with pytest.raises(ValueError, match="cannot fit"):
        bounded_windows(index, lambda value: False)


def test_semantic_search_aggregates_windows_without_changing_parent_id() -> None:
    text = "ಬೆಂಗಳೂರು छात्र scholarship " * 8
    doc = Document("doc", text, "synthetic://doc", "test", "test", "und", None, "synthetic")
    index = PassageIndex.build("test", (doc,))
    result = SemanticIndex(index, SmallWindowEncoder()).search("scholarship")
    assert len(result) == 1
    assert result[0].passage == index.passages[0]

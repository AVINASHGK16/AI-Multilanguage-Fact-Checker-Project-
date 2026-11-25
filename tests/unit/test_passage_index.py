from aiml24.evidence_evaluation.assessment import (
    CandidatePassage,
    SourceProvenanceStatus,
    SourceRecord,
    assess_evidence,
)
from aiml24.retrieval.passage_index import Document, PassageIndex


def doc(identifier: str, text: str, language: str) -> Document:
    return Document(
        identifier,
        text,
        "synthetic://" + identifier,
        "Synthetic test",
        "Fixture",
        language,
        None,
        "synthetic",
    )


def test_index_exact_offsets_and_determinism() -> None:
    docs = (
        doc("kn", "ಕರ್ನಾಟಕ ವಿದ್ಯಾರ್ಥಿಗಳು ₹12,000.\n\nಬೆಂಗಳೂರು Metro", "kn"),
        doc("hi", "दिल्ली योजना 2026।", "hi"),
        doc("en", "Café students 2025.\n\nOther city 2026.", "en"),
    )
    index = PassageIndex.build("synthetic", docs)
    assert index == PassageIndex.build("synthetic", tuple(reversed(docs)))
    assert len(index.passages) == 5
    for passage in index.passages:
        assert passage.document.text[passage.start_char : passage.end_char] == passage.text
        assert index.get(passage.passage_id) == passage
    assert index.search("दिल्ली")[0].passage.document.language == "hi"
    assert index.search("ಕರ್ನಾಟಕ")[0].passage.document.language == "kn"
    assert index.search("students")[0].passage.document.language == "en"
    assert not index.search("unrelated")


def test_empty_and_duplicate_documents() -> None:
    assert not PassageIndex.build("x", (doc("a", " \n\n", "en"),)).passages
    import pytest

    with pytest.raises(ValueError):
        PassageIndex.build("x", (doc("a", "one", "en"), doc("a", "two", "en")))


def test_synthetic_passage_cannot_be_eligible() -> None:
    p = PassageIndex.build("synthetic", (doc("a", "students", "en"),)).passages[0]
    candidate = CandidatePassage(
        p.passage_id,
        p.text,
        SourceRecord(
            p.document.source_identifier,
            p.document.publisher,
            SourceProvenanceStatus.SYNTHETIC,
            p.text,
            None,
        ),
        "BM25",
        1.0,
    )
    assert assess_evidence("students", candidate).readiness == "excluded"


def test_ranking_metadata_and_tie_breaking() -> None:
    docs = (doc("a", "scheme scheme 2026", "en"), doc("b", "scheme 2025", "en"))
    index = PassageIndex.build("fixture", docs)
    hits = index.search("scheme")
    assert hits[0].passage.document.document_id == "a"
    assert hits[0].score > hits[1].score > 0
    assert hits[0].method == "BM25"
    assert hits[0].passage.document.publisher == "Synthetic test"
    assert hits[0].passage.document.source_identifier == "synthetic://a"
    tied = PassageIndex.build("fixture", (doc("a", "scheme", "en"), doc("b", "scheme", "en")))
    assert [hit.passage.passage_id for hit in tied.search("scheme")] == sorted(
        hit.passage.passage_id for hit in tied.search("scheme")
    )

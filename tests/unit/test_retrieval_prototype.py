import json

from aiml24.retrieval.prototype import CORPUS, retrieve


def test_candidates_rank_synthetic_education_passage_and_filter_no_result() -> None:
    for candidate in ("A", "B"):
        corpus_id, hits, _ = retrieve("Karnataka government students ₹50,000", candidate, 3)
        assert corpus_id == "m3-e1-synthetic-v1"
        assert hits[0].document_id == "syn-en-education-2027"
        assert all(hit.score > 0 for hit in hits)
    assert retrieve("unmatched vocabulary", "B", 3)[1] == ()


def test_retrieval_is_deterministic_and_preserves_source_excerpt() -> None:
    _, first, _ = retrieve("2027 ₹50,000", "B", 3)
    _, second, _ = retrieve("2027 ₹50,000", "B", 3)
    assert [(hit.passage_id, hit.rank) for hit in first] == [
        (hit.passage_id, hit.rank) for hit in second
    ]
    assert all(hit.url.startswith("synthetic://") and hit.excerpt for hit in first)
    assert [hit.score for hit in first] == sorted((hit.score for hit in first), reverse=True)
    corpus_excerpts = {
        passage["passage_id"]: passage["excerpt"]
        for passage in json.loads(CORPUS.read_text(encoding="utf-8"))["passages"]
    }
    assert all(corpus_excerpts[hit.passage_id] == hit.excerpt for hit in first)

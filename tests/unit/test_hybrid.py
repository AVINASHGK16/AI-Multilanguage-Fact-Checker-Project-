import pytest

from aiml24.retrieval.hybrid import HybridRetriever
from aiml24.retrieval.passage_index import Document, PassageIndex
from aiml24.retrieval.semantic import SemanticIndex


class Encoder:
    def __init__(self) -> None:
        self.calls: list[str] = []

    def encode(self, text: str) -> tuple[float, ...]:
        self.calls.append(text)
        return (1.0,) + (0.0,) * 383


def index() -> PassageIndex:
    return PassageIndex.build(
        "test",
        tuple(
            Document(x, text, "synthetic://" + x, "test", x, "en", None, "synthetic")
            for x, text in [("a", "apple"), ("b", "banana")]
        ),
    )


def test_rrf_and_cache() -> None:
    data = index()
    encoder = Encoder()
    engine = HybridRetriever(data, SemanticIndex(data, encoder))
    result = engine.search("apple", "hybrid")
    hit = next(hit for hit in result.hits if hit.passage.document.document_id == "a")
    assert hit.bm25_rank == 1 and hit.semantic_rank is not None
    assert hit.score == pytest.approx(1 / 61 + 1 / (60 + hit.semantic_rank))
    assert len({h.passage.passage_id for h in result.hits}) == len(result.hits)
    engine.search("apple", "hybrid")
    assert sum(text.startswith("passage:") for text in encoder.calls) == 2


def test_unavailable_is_explicit_and_bm25_independent() -> None:
    engine = HybridRetriever(index())
    assert engine.search("apple", "bm25").status == "completed"
    for mode in ("semantic", "hybrid"):
        result = engine.search("apple", mode)
        assert result.status == "unavailable" and not result.hits
    assert not engine.search("unrelated", "bm25").hits
    with pytest.raises(ValueError):
        engine.search("  ", "bm25")
    with pytest.raises(ValueError):
        engine.search("apple", "bm25", 21)


def test_candidate_pool_ties_and_unicode_metadata() -> None:
    data = PassageIndex.build(
        "ಕನ್ನಡ",
        tuple(
            Document(
                str(i),
                "ಬೆಂಗಳೂರು",
                "synthetic://" + str(i),
                "fixture",
                str(i),
                "kn",
                None,
                "synthetic",
            )
            for i in range(4)
        ),
    )
    engine = HybridRetriever(data, SemanticIndex(data, Encoder()), candidate_pool=2)
    result = engine.search("ಬೆಂಗಳೂರು", "hybrid", top_k=2)
    assert result.query == "ಬೆಂಗಳೂರು"
    assert len(result.hits) == 2
    assert [hit.passage.passage_id for hit in result.hits] == sorted(
        hit.passage.passage_id for hit in result.hits
    )
    assert all(hit.passage.document.language == "kn" for hit in result.hits)
    assert all(hit.passage.text == "ಬೆಂಗಳೂರು" for hit in result.hits)

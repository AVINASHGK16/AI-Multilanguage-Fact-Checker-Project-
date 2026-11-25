import pytest

from aiml24.retrieval.passage_index import Document, PassageIndex
from aiml24.retrieval.semantic import (
    LocalE5Encoder,
    ModelUnavailableError,
    SemanticIndex,
    _normalize,
)


class FakeEncoder:
    def __init__(self) -> None:
        self.calls: list[str] = []

    def encode(self, text: str) -> tuple[float, ...]:
        self.calls.append(text)
        return (1.0,) + (0.0,) * 383


def test_prefixes_cache_and_unicode() -> None:
    doc = Document("one", "ಬೆಂಗಳೂರು", "synthetic://one", "test", "test", "kn", None, "synthetic")
    index = PassageIndex.build("test", (doc,))
    encoder = FakeEncoder()
    semantic = SemanticIndex(index, encoder)
    first = semantic.search("ಬೆಂಗಳೂರು")
    assert first[0].passage.text == "ಬೆಂಗಳೂರು"
    assert first[0].score == 1.0
    semantic.search("ಬೆಂಗಳೂರು")
    assert encoder.calls == ["query: ಬೆಂಗಳೂರು", "passage: ಬೆಂಗಳೂರು", "query: ಬೆಂಗಳೂರು"]
    with pytest.raises(ValueError):
        semantic.search("  ")


def test_invalid_vectors_and_missing_model(tmp_path) -> None:
    with pytest.raises(ValueError):
        _normalize((1.0,))
    with pytest.raises(ValueError):
        _normalize((float("nan"),) * 384)
    with pytest.raises(ModelUnavailableError):
        LocalE5Encoder(tmp_path / "missing").encode("query: hello")

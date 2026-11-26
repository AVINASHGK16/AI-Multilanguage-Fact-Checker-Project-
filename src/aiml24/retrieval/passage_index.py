"""Deterministic, exact-text passage indexing for local retrieval experiments."""

from __future__ import annotations

import hashlib
import math
import re
from collections.abc import Callable
from dataclasses import dataclass

from aiml24.retrieval.prototype import _tokens


@dataclass(frozen=True)
class Document:
    document_id: str
    text: str
    source_identifier: str
    publisher: str
    title: str
    language: str
    published_at: str | None
    admission_status: str
    capture_sha256: str | None = None


@dataclass(frozen=True)
class Passage:
    passage_id: str
    document: Document
    text: str
    start_char: int
    end_char: int
    text_sha256: str
    parent_passage_id: str | None = None


def bounded_windows(index: PassageIndex, fits: Callable[[str], bool]) -> PassageIndex:
    """Split paragraphs into exact contiguous, token-bounded source slices."""
    windows: list[Passage] = []
    for parent in index.passages:
        if fits(parent.text):
            windows.append(parent)
            continue
        start = 0
        while start < len(parent.text):
            low, high, end = start + 1, len(parent.text), start
            while low <= high:
                middle = (low + high) // 2
                if fits(parent.text[start:middle]):
                    end, low = middle, middle + 1
                else:
                    high = middle - 1
            if end == start:
                raise ValueError("A source character cannot fit the E5 token limit")
            text = parent.text[start:end]
            if not fits(text):
                raise ValueError("Window exceeds the E5 token limit")
            absolute_start = parent.start_char + start
            absolute_end = parent.start_char + end
            windows.append(
                Passage(
                    f"{parent.passage_id}/w{start}:{end}",
                    parent.document,
                    text,
                    absolute_start,
                    absolute_end,
                    hashlib.sha256(text.encode("utf-8")).hexdigest(),
                    parent.passage_id,
                )
            )
            start = end
    return PassageIndex(index.corpus_id, index.version + "+e5-windows-v1", tuple(windows))


@dataclass(frozen=True)
class Hit:
    passage: Passage
    score: float
    method: str = "BM25"


@dataclass(frozen=True)
class PassageIndex:
    corpus_id: str
    version: str
    passages: tuple[Passage, ...]

    @classmethod
    def build(cls, corpus_id: str, documents: tuple[Document, ...]) -> PassageIndex:
        seen: set[str] = set()
        result: list[Passage] = []
        for document in sorted(documents, key=lambda item: item.document_id):
            if document.document_id in seen:
                raise ValueError("Duplicate document ID")
            seen.add(document.document_id)
            for match in re.finditer(r"[^\r\n]+(?:\r?\n(?!\r?\n)[^\r\n]+)*", document.text):
                start, end = match.span()
                while start < end and document.text[start].isspace():
                    start += 1
                while end > start and document.text[end - 1].isspace():
                    end -= 1
                if start == end:
                    continue
                excerpt = document.text[start:end]
                digest = hashlib.sha256(excerpt.encode("utf-8")).hexdigest()
                identity = hashlib.sha256(document.document_id.encode("utf-8")).hexdigest()[:16]
                result.append(
                    Passage(f"{identity}:{start}:{end}", document, excerpt, start, end, digest)
                )
        return cls(corpus_id, "paragraph-v1", tuple(result))

    def get(self, passage_id: str) -> Passage | None:
        return next((item for item in self.passages if item.passage_id == passage_id), None)

    def search(self, query: str, top_k: int = 3) -> tuple[Hit, ...]:
        if not 1 <= top_k <= 100:
            raise ValueError("top_k must be between 1 and 100")
        terms = _tokens(query)
        corpus = [_tokens(p.text) for p in self.passages]
        if not terms or not corpus:
            return ()
        avg = sum(map(len, corpus)) / len(corpus)
        if avg == 0:
            return ()
        hits = []
        for passage, tokens in zip(self.passages, corpus, strict=True):
            score = sum(
                math.log(
                    (len(corpus) - sum(term in row for row in corpus) + 0.5)
                    / (sum(term in row for row in corpus) + 0.5)
                    + 1
                )
                * (tokens.count(term) * 2.5)
                / (tokens.count(term) + 1.5 * (0.25 + 0.75 * len(tokens) / avg))
                for term in terms
                if term in tokens
            )
            if score > 0:
                hits.append(Hit(passage, score))
        return tuple(sorted(hits, key=lambda item: (-item.score, item.passage.passage_id))[:top_k])

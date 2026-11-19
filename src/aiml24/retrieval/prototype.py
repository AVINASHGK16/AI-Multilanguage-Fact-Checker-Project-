"""M3-E1 local lexical retrieval over a checked-in synthetic corpus."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter_ns

from aiml24.contracts.models import RawInput
from aiml24.input_understanding.tokenization import tokenize_candidate_b

CORPUS = Path(__file__).parents[3] / "tests" / "fixtures" / "m3_e1_corpus.json"


@dataclass(frozen=True)
class RetrievalHit:
    document_id: str
    passage_id: str
    title: str
    publisher: str
    url: str
    excerpt: str
    language: str
    published_at: str | None
    captured_at: str
    provenance_verified: bool
    score: float
    rank: int


def _tokens(text: str) -> list[str]:
    raw = RawInput(
        text=text, received_at=__import__("datetime").datetime.now(__import__("datetime").UTC)
    )
    return [t.text.casefold() for t in tokenize_candidate_b(raw, text).tokens if t.kind != "punct"]


def retrieve(query: str, candidate: str, top_k: int) -> tuple[str, tuple[RetrievalHit, ...], int]:
    start = perf_counter_ns()
    data = json.loads(CORPUS.read_text(encoding="utf-8"))
    q = _tokens(query)
    docs = data["passages"]
    if not q:
        return data["corpus_id"], (), perf_counter_ns() - start
    corpus = [_tokens(d["excerpt"]) for d in docs]
    n = len(corpus)
    avg = sum(map(len, corpus)) / n
    scores = []
    for d, tokens in zip(docs, corpus):
        if candidate == "A":
            score = float(sum(token in tokens for token in q))
        else:
            score = sum(
                math.log(
                    (n - sum(token in x for x in corpus) + 0.5)
                    / (sum(token in x for x in corpus) + 0.5)
                    + 1
                )
                * (
                    (tokens.count(token) * 2.5)
                    / (tokens.count(token) + 1.5 * (1 - 0.75 + 0.75 * len(tokens) / avg))
                )
                for token in q
                if token in tokens
            )
        if score > 0:
            scores.append((score, d))
    scores.sort(key=lambda item: (-item[0], item[1]["passage_id"]))
    return (
        data["corpus_id"],
        tuple(
            RetrievalHit(
                **{
                    k: d[k]
                    for k in (
                        "document_id",
                        "passage_id",
                        "title",
                        "publisher",
                        "url",
                        "excerpt",
                        "language",
                        "published_at",
                        "captured_at",
                        "provenance_verified",
                    )
                },
                score=score,
                rank=i + 1,
            )
            for i, (score, d) in enumerate(scores[:top_k])
        ),
        perf_counter_ns() - start,
    )

"""Experimental retrieval modes and reciprocal-rank fusion, without verdicts."""

from __future__ import annotations

from dataclasses import dataclass
from time import perf_counter_ns
from typing import Literal

from aiml24.retrieval.passage_index import Passage, PassageIndex
from aiml24.retrieval.semantic import MODEL_ID, MODEL_REVISION, ModelUnavailableError, SemanticIndex

Mode = Literal["bm25", "semantic", "hybrid"]


@dataclass(frozen=True)
class RankedPassage:
    passage: Passage
    rank: int
    bm25_rank: int | None
    semantic_rank: int | None
    score: float


@dataclass(frozen=True)
class RetrievalResult:
    query: str
    method: Mode
    corpus_id: str
    index_version: str
    model_identifier: str | None
    model_revision: str | None
    hits: tuple[RankedPassage, ...]
    latency_ns: int
    status: str
    error: str | None = None


class HybridRetriever:
    def __init__(
        self,
        index: PassageIndex,
        semantic: SemanticIndex | None = None,
        *,
        rrf_k: int = 60,
        candidate_pool: int = 20,
    ) -> None:
        if rrf_k < 1 or not 1 <= candidate_pool <= 100:
            raise ValueError("Invalid RRF configuration")
        if semantic is not None and semantic.index != index:
            raise ValueError("Semantic index must match selected corpus")
        self.index, self.semantic, self.rrf_k, self.candidate_pool = (
            index,
            semantic,
            rrf_k,
            candidate_pool,
        )

    def search(self, query: str, mode: Mode, top_k: int = 3) -> RetrievalResult:
        start = perf_counter_ns()
        if (
            mode not in {"bm25", "semantic", "hybrid"}
            or not query.strip()
            or not 1 <= top_k <= self.candidate_pool
        ):
            raise ValueError("Invalid mode, query or top_k")
        try:
            lexical = self.index.search(query, self.candidate_pool) if mode != "semantic" else ()
            if mode != "bm25":
                if self.semantic is None:
                    raise ModelUnavailableError("Semantic model not configured")
                dense = self.semantic.search(query, self.candidate_pool)
            else:
                dense = ()
        except ModelUnavailableError as error:
            return RetrievalResult(
                query,
                mode,
                self.index.corpus_id,
                self.index.version,
                MODEL_ID,
                MODEL_REVISION,
                (),
                perf_counter_ns() - start,
                "unavailable",
                str(error),
            )
        scores: dict[str, float] = {}
        passages: dict[str, Passage] = {}
        bm_ranks: dict[str, int] = {}
        sem_ranks: dict[str, int] = {}
        for rank, hit in enumerate(lexical, 1):
            key = hit.passage.passage_id
            passages[key] = hit.passage
            bm_ranks[key] = rank
            scores[key] = 1 / (self.rrf_k + rank) if mode == "hybrid" else hit.score
        for rank, dense_hit in enumerate(dense, 1):
            key = dense_hit.passage.passage_id
            passages[key] = dense_hit.passage
            sem_ranks[key] = rank
            scores[key] = scores.get(key, 0.0) + (
                1 / (self.rrf_k + rank) if mode == "hybrid" else dense_hit.score
            )
        ordered = sorted(scores, key=lambda key: (-scores[key], key))[:top_k]
        hits = tuple(
            RankedPassage(passages[key], rank, bm_ranks.get(key), sem_ranks.get(key), scores[key])
            for rank, key in enumerate(ordered, 1)
        )
        return RetrievalResult(
            query,
            mode,
            self.index.corpus_id,
            self.index.version,
            MODEL_ID if mode != "bm25" else None,
            MODEL_REVISION if mode != "bm25" else None,
            hits,
            perf_counter_ns() - start,
            "completed",
        )

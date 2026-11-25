"""Admission-aware PIB-to-hybrid adapter for the existing coordinator."""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

from aiml24.orchestration.synchronous import RetrievalBatch, RetrievalMode
from aiml24.retrieval.hybrid import HybridRetriever
from aiml24.retrieval.passage_index import Document, PassageIndex
from aiml24.retrieval.real_source import _admitted, _validated_candidate
from aiml24.retrieval.semantic import Encoder, SemanticIndex


class PIBHybridProvider:
    mode = RetrievalMode.REAL_SOURCE

    def __init__(self, manifest: Path, capture_root: Path, encoder: Encoder, top_k: int = 3):
        self.manifest, self.capture_root, self.encoder, self.top_k = (
            manifest,
            capture_root,
            encoder,
            top_k,
        )
        self._engine: HybridRetriever | None = None
        self._key: tuple[tuple[str, str], ...] | None = None

    def retrieve_candidates(self, original_claim: str) -> RetrievalBatch:
        try:
            payload = json.loads(self.manifest.read_text(encoding="utf-8"))
            records = payload["passages"]
            if not isinstance(payload, dict) or not isinstance(records, list):
                raise ValueError("Invalid manifest")
            candidates = [
                candidate
                for row in records
                if _admitted(row)
                and (candidate := _validated_candidate(row, self.capture_root)) is not None
            ]
        except (OSError, ValueError, TypeError, KeyError):
            return RetrievalBatch(
                self.mode, None, (), False, ("PIB corpus unavailable or invalid.",)
            )
        corpus_id = payload.get("corpus_id")
        if not isinstance(corpus_id, str) or not corpus_id.strip():
            return RetrievalBatch(self.mode, None, (), False, ("PIB corpus ID is missing.",))
        if not candidates:
            return RetrievalBatch(
                self.mode, corpus_id, (), False, ("No admitted, intact PIB records are available.",)
            )
        docs = tuple(
            Document(
                c.passage_id,
                c.excerpt,
                c.source.source_identifier,
                c.source.publisher,
                c.passage_id,
                c.language.value,
                c.source.published_at.isoformat() if c.source.published_at else None,
                c.source.provenance_status.value,
            )
            for c in candidates
        )
        try:
            index = PassageIndex.build(corpus_id, docs)
        except ValueError:
            return RetrievalBatch(
                self.mode, corpus_id, (), False, ("PIB corpus contains duplicate passage IDs.",)
            )
        if len(index.passages) != len(candidates) or any(
            p.text != p.document.text for p in index.passages
        ):
            return RetrievalBatch(
                self.mode,
                corpus_id,
                (),
                False,
                ("PIB passages must match indexed text exactly.",),
                True,
            )
        key = tuple((p.passage_id, p.text_sha256) for p in index.passages)
        if self._engine is None or self._key != key:
            self._engine = HybridRetriever(index, SemanticIndex(index, self.encoder))
            self._key = key
        try:
            result = self._engine.search(original_claim, "hybrid", self.top_k)
        except ValueError as error:
            return RetrievalBatch(self.mode, corpus_id, (), False, (str(error),), True)
        if result.status != "completed":
            return RetrievalBatch(
                self.mode, corpus_id, (), False, (result.error or "E5 unavailable",), True
            )
        by_id = {candidate.passage_id: candidate for candidate in candidates}
        hits = tuple(
            replace(
                by_id[hit.passage.document.document_id],
                retrieval_method="hybrid_rrf",
                retrieval_score=hit.score,
                bm25_rank=hit.bm25_rank,
                semantic_rank=hit.semantic_rank,
            )
            for hit in result.hits
        )
        return RetrievalBatch(
            self.mode,
            corpus_id,
            hits,
            True,
            ("Hybrid ranking does not establish semantic relevance or truth.",),
        )

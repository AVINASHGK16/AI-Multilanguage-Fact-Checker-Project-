"""Experimental local E5 retrieval; no source admission or factual verdicts."""

from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from aiml24.retrieval.passage_index import Passage, PassageIndex, bounded_windows

MODEL_ID = "intfloat/multilingual-e5-small"
MODEL_REVISION = "614241f622f53c4eeff9890bdc4f31cfecc418b3"
DIMENSION = 384
MAX_TOKENS = 512
ARTIFACT_HASHES = {
    "config.json": "69137736cab8b8903a07fe8afaafdda25aac55415a12a55d1bffa9f581abf959",
    "model.safetensors": "1a55775f53449dac10a2bcbc312469fac40b96d53198c407081a831f81c98477",
    "sentencepiece.bpe.model": "cfc8146abe2a0488e9e2a0c56de7952f7c11ab059eca145a0a727afce0db2865",
    "special_tokens_map.json": "d05497f1da52c5e09554c0cd874037a083e1dc1b9cfd48034d1c717f1afc07a7",
    "tokenizer_config.json": "a1d6bc8734a6f635dc158508bef000f8e2e5a759c7d92f984b2c86e5ff53425b",
    "tokenizer.json": "0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39",
}


class ModelUnavailableError(RuntimeError):
    """A configured local embedding model could not be loaded."""


class Encoder(Protocol):
    def encode(self, text: str) -> tuple[float, ...]: ...


class LocalE5Encoder:
    """Lazy, local-only model loading; reject oversized input rather than truncate."""

    def __init__(self, model_dir: Path) -> None:
        self.path = model_dir
        self._tokenizer: Any = None
        self._model: Any = None

    def encode(self, text: str) -> tuple[float, ...]:
        try:
            import torch  # type: ignore[import-not-found]
            from transformers import AutoModel, AutoTokenizer  # type: ignore[import-not-found]

            if self._model is None:
                for name, expected in ARTIFACT_HASHES.items():
                    with (self.path / name).open("rb") as artifact:
                        if hashlib.file_digest(artifact, "sha256").hexdigest() != expected:
                            raise ModelUnavailableError(f"E5 artifact checksum mismatch: {name}")
                self._tokenizer = AutoTokenizer.from_pretrained(
                    self.path, local_files_only=True, trust_remote_code=False
                )
                self._model = AutoModel.from_pretrained(
                    self.path, local_files_only=True, trust_remote_code=False
                ).eval()
            encoded = self._tokenizer(text, truncation=False, return_tensors="pt")
            if encoded["input_ids"].shape[1] > MAX_TOKENS:
                raise ValueError("Input exceeds 512 model tokens; no truncation was performed")
            with torch.inference_mode():
                hidden = self._model(**encoded).last_hidden_state
                mask = encoded["attention_mask"].unsqueeze(-1)
                vector = (hidden * mask).sum(dim=1) / mask.sum(dim=1)
            return tuple(float(value) for value in vector[0].tolist())
        except ValueError:
            raise
        except Exception as exc:
            raise ModelUnavailableError(
                f"Local E5 inference unavailable ({type(exc).__name__})"
            ) from exc

    def fits_passage(self, text: str) -> bool:
        """Check the complete prefixed passage, including special tokens, without truncation."""
        if self._tokenizer is None:
            try:
                from transformers import AutoTokenizer

                for name, expected in ARTIFACT_HASHES.items():
                    with (self.path / name).open("rb") as artifact:
                        if hashlib.file_digest(artifact, "sha256").hexdigest() != expected:
                            raise ModelUnavailableError(f"E5 artifact checksum mismatch: {name}")
                self._tokenizer = AutoTokenizer.from_pretrained(
                    self.path, local_files_only=True, trust_remote_code=False
                )
            except Exception as exc:
                raise ModelUnavailableError(
                    f"Local E5 tokenizer unavailable ({type(exc).__name__})"
                ) from exc
        encoded = self._tokenizer("passage: " + text, truncation=False, verbose=False)
        return len(encoded["input_ids"]) <= MAX_TOKENS


@dataclass(frozen=True)
class SemanticHit:
    passage: Passage
    score: float
    rank: int
    model_identifier: str = MODEL_ID
    model_revision: str = MODEL_REVISION
    method: str = "semantic"


def _normalize(values: tuple[float, ...]) -> tuple[float, ...]:
    if len(values) != DIMENSION or not all(math.isfinite(value) for value in values):
        raise ValueError("Invalid embedding dimension or non-finite values")
    norm = math.sqrt(sum(value * value for value in values))
    if norm == 0:
        raise ValueError("Zero embedding")
    return tuple(value / norm for value in values)


class SemanticIndex:
    def __init__(self, index: PassageIndex, encoder: Encoder) -> None:
        self.index = index
        self.encoder = encoder
        self._cache: dict[tuple[str, str, str, str], tuple[float, ...]] = {}
        self._windows: tuple[tuple[Passage, Passage], ...] | None = None

    def search(self, query: str, top_k: int = 3) -> tuple[SemanticHit, ...]:
        if not query.strip() or not 1 <= top_k <= 100:
            raise ValueError("Query must be non-empty and top_k between 1 and 100")
        query_vector = _normalize(self.encoder.encode("query: " + query))
        if self._windows is None:
            fits = getattr(self.encoder, "fits_passage", None)
            pairs: list[tuple[Passage, Passage]] = []
            for parent in self.index.passages:
                single = PassageIndex(self.index.corpus_id, self.index.version, (parent,))
                children = bounded_windows(single, fits).passages if fits is not None else (parent,)
                pairs.extend((parent, child) for child in children)
            self._windows = tuple(pairs)
        scores: dict[str, tuple[float, Passage]] = {}
        for parent, passage in self._windows:
            key = (MODEL_REVISION, self.index.version, passage.passage_id, passage.text_sha256)
            if key not in self._cache:
                self._cache[key] = _normalize(self.encoder.encode("passage: " + passage.text))
            score = sum(a * b for a, b in zip(query_vector, self._cache[key], strict=True))
            if parent.passage_id not in scores or score > scores[parent.passage_id][0]:
                scores[parent.passage_id] = (score, parent)
        ranked = sorted(scores.values(), key=lambda item: (-item[0], item[1].passage_id))[:top_k]
        return tuple(
            SemanticHit(passage, score, i + 1) for i, (score, passage) in enumerate(ranked)
        )

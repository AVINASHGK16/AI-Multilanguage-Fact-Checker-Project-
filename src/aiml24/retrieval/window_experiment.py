"""Experimental overlapping source windows; not used by the production provider."""

from __future__ import annotations

import hashlib
from collections.abc import Callable

from aiml24.retrieval.passage_index import Passage, PassageIndex


def overlapping_windows(
    index: PassageIndex,
    fits: Callable[[str], bool],
    token_offsets: Callable[[str], list[tuple[int, int]]],
    overlap_tokens: int,
) -> PassageIndex:
    """Window each parent independently, retaining exact text and token-based overlap."""
    if overlap_tokens < 0:
        raise ValueError("overlap_tokens must be non-negative")
    result: list[Passage] = []
    for parent in index.passages:
        start = 0
        while start < len(parent.text):
            lo, hi, end = start + 1, len(parent.text), start
            while lo <= hi:
                middle = (lo + hi) // 2
                if fits(parent.text[start:middle]):
                    end, lo = middle, middle + 1
                else:
                    hi = middle - 1
            if end <= start:
                raise ValueError("Source character exceeds token limit")
            text = parent.text[start:end]
            if not fits(text):
                raise ValueError("Window exceeds token limit")
            result.append(
                Passage(
                    f"{parent.passage_id}/o{overlap_tokens}:{start}:{end}",
                    parent.document,
                    text,
                    parent.start_char + start,
                    parent.start_char + end,
                    hashlib.sha256(text.encode("utf-8")).hexdigest(),
                    parent.passage_id,
                )
            )
            if end == len(parent.text):
                break
            offsets = [(a, b) for a, b in token_offsets(text) if b > a]
            new_start = end
            if overlap_tokens and offsets:
                new_start = start + offsets[max(0, len(offsets) - overlap_tokens)][0]
            if new_start <= start or new_start > end:
                raise ValueError("Token overlap prevents forward progress")
            start = new_start
    return PassageIndex(
        index.corpus_id, index.version + f"+overlap-{overlap_tokens}", tuple(result)
    )

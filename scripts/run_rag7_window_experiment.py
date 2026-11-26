"""Controlled synthetic boundary probe with an existing local E5 artifact."""

import argparse
import hashlib
import json
from pathlib import Path

from aiml24.retrieval.passage_index import Document, PassageIndex
from aiml24.retrieval.semantic import LocalE5Encoder, _normalize
from aiml24.retrieval.window_experiment import overlapping_windows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    args = parser.parse_args()
    encoder = LocalE5Encoder(args.model)
    encoder.fits_passage("initialise tokenizer")
    tokenizer = encoder._tokenizer  # The experiment uses the model's own offset mapping.

    def fits(text: str) -> bool:
        return len(tokenizer("passage: " + text, truncation=False)["input_ids"]) <= 64

    def offsets(text: str) -> list[tuple[int, int]]:
        return tokenizer(text, add_special_tokens=False, return_offsets_mapping=True)[
            "offset_mapping"
        ]

    phrase = "eligible students must enroll before 15 September"
    index = None
    plain = None
    for prefix in range(20, 100):
        text = "routine " * prefix + phrase + " routine" * 100
        doc = Document(
            "synthetic-boundary",
            text,
            "synthetic://boundary",
            "test-only",
            "test",
            "en",
            None,
            "synthetic",
            hashlib.sha256(text.encode()).hexdigest(),
        )
        index = PassageIndex.build("synthetic-test-only", (doc,))
        plain = overlapping_windows(index, fits, offsets, 0)
        if not any(phrase in p.text for p in plain.passages):
            break
    assert index is not None and plain is not None
    overlap = overlapping_windows(index, fits, offsets, 16)
    query = _normalize(encoder.encode("query: " + phrase))
    for name, windows in (("nonoverlap", plain), ("overlap16", overlap)):
        scores = []
        for window in windows.passages:
            vector = _normalize(encoder.encode("passage: " + window.text))
            scores.append(sum(a * b for a, b in zip(query, vector, strict=True)))
            assert window.document.text[window.start_char : window.end_char] == window.text
            assert fits(window.text)
        print(
            json.dumps(
                {
                    "policy": name,
                    "window_count": len(windows.passages),
                    "phrase_in_one_window": any(phrase in p.text for p in windows.passages),
                    "max_cosine": max(scores),
                    "parent_capture_sha256": index.passages[0].document.capture_sha256,
                }
            )
        )


if __name__ == "__main__":
    main()

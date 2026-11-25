"""Run developer-authored retrieval examples against the local E5 model."""

import json
import sys
import time
from pathlib import Path

from aiml24.retrieval.passage_index import Document, PassageIndex
from aiml24.retrieval.semantic import LocalE5Encoder, SemanticIndex

data = json.loads(Path("tests/fixtures/rag1_synthetic.json").read_text(encoding="utf-8"))
index = PassageIndex.build(data["corpus_id"], tuple(Document(**row) for row in data["documents"]))
semantic = SemanticIndex(index, LocalE5Encoder(Path(sys.argv[1])))
cases = [
    ("ಕರ್ನಾಟಕ", "kn-1"),
    ("दिल्ली", "hi-1"),
    ("students", "en-1"),
    ("ಶಿಕ್ಷಾರ್ಥಿಗಳಿಗೆ ಸಹಾಯ", "kn-1"),
    ("विद्यार्थियों को सहायता", "hi-1"),
    ("student scholarship", "kn-1"),
    ("मुंबई योजना", "hi-1"),
    ("2025 students", "en-1"),
    ("ocean penguin", None),
    ("ಬೆಂಗಳೂರು Metro", "kn-1"),
]
for query, expected in cases:
    start = time.perf_counter()
    lexical = index.search(query)
    lexical_ms = (time.perf_counter() - start) * 1000
    start = time.perf_counter()
    dense = semantic.search(query)
    dense_ms = (time.perf_counter() - start) * 1000
    print(
        json.dumps(
            {
                "query": query,
                "expected_document": expected,
                "bm25_ms": lexical_ms,
                "bm25": [
                    {
                        "id": h.passage.passage_id,
                        "document": h.passage.document.document_id,
                        "score": h.score,
                    }
                    for h in lexical
                ],
                "semantic_ms": dense_ms,
                "semantic": [
                    {
                        "id": h.passage.passage_id,
                        "document": h.passage.document.document_id,
                        "score": h.score,
                    }
                    for h in dense
                ],
            },
            ensure_ascii=True,
        ),
        flush=True,
    )

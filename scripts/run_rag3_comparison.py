"""Run real E5 and lexical retrieval on identical developer-authored queries."""

import json
import sys
from pathlib import Path

from aiml24.retrieval.hybrid import HybridRetriever
from aiml24.retrieval.passage_index import Document, PassageIndex
from aiml24.retrieval.semantic import LocalE5Encoder, SemanticIndex

data = json.loads(Path("tests/fixtures/rag1_synthetic.json").read_text(encoding="utf-8"))
index = PassageIndex.build(data["corpus_id"], tuple(Document(**item) for item in data["documents"]))
engine = HybridRetriever(index, SemanticIndex(index, LocalE5Encoder(Path(sys.argv[1]))))
cases = [
    ("ಕರ್ನಾಟಕ", "kn-1"),
    ("दिल्ली", "hi-1"),
    ("students", "en-1"),
    ("ಶಿಕ್ಷಾರ್ಥಿಗಳಿಗೆ ಸಹಾಯ", "kn-1"),
    ("विद्यार्थियों को सहायता", "hi-1"),
    ("student scholarship", "kn-1"),
    ("2025 students", "en-1"),
    ("मुंबई योजना", "hi-1"),
    ("ocean penguin", None),
    ("ಬೆಂಗಳೂರು Metro", "kn-1"),
]
for query, expected in cases:
    results = {}
    for mode in ("bm25", "semantic", "hybrid"):
        result = engine.search(query, mode)
        results[mode] = {
            "ms": result.latency_ns / 1e6,
            "status": result.status,
            "hits": [
                {
                    "id": hit.passage.passage_id,
                    "document": hit.passage.document.document_id,
                    "score": hit.score,
                    "bm25_rank": hit.bm25_rank,
                    "semantic_rank": hit.semantic_rank,
                }
                for hit in result.hits
            ],
        }
    print(
        json.dumps({"query": query, "expected_document": expected, **results}, ensure_ascii=True),
        flush=True,
    )

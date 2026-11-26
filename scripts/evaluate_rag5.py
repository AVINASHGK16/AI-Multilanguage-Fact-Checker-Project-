"""Evaluate frozen developer judgments without using NLI-generated labels."""

import json
import math
import sys
from collections import defaultdict
from pathlib import Path

from aiml24.retrieval.hybrid import HybridRetriever
from aiml24.retrieval.passage_index import Document, PassageIndex
from aiml24.retrieval.semantic import LocalE5Encoder, SemanticIndex

corpus = json.loads(Path("tests/fixtures/rag1_synthetic.json").read_text(encoding="utf-8"))
cases = json.loads(Path("tests/fixtures/rag5_relevance.json").read_text(encoding="utf-8"))
index = PassageIndex.build(
    corpus["corpus_id"], tuple(Document(**row) for row in corpus["documents"])
)
engine = HybridRetriever(index, SemanticIndex(index, LocalE5Encoder(Path(sys.argv[1]))))
metrics = defaultdict(list)
for case in cases:
    for method in ("bm25", "semantic", "hybrid"):
        result = engine.search(case["query"], method, top_k=10)
        if result.status != "completed":
            raise RuntimeError(f"{method} retrieval failed: {result.error}")
        ids = [hit.passage.passage_id for hit in result.hits]
        relevant = set(case["relevant"])
        ranks = [i + 1 for i, value in enumerate(ids) if value in relevant]
        row = {
            "query": case["query"],
            "language": case["language"],
            "method": method,
            "hits": ids,
            "latency_ms": result.latency_ns / 1e6,
            "relevant": list(relevant),
        }
        if relevant:
            row.update(
                recall3=len(relevant.intersection(ids[:3])) / len(relevant),
                recall5=len(relevant.intersection(ids[:5])) / len(relevant),
                mrr10=1 / min(ranks) if ranks else 0,
                ndcg10=sum(1 / math.log2(rank + 1) for rank in ranks)
                / sum(1 / math.log2(rank + 1) for rank in range(1, min(len(relevant), 10) + 1)),
            )
        metrics[(method, case["language"])].append(row)
        print(json.dumps(row, ensure_ascii=True), flush=True)
for (method, language), rows in metrics.items():
    judged = [row for row in rows if row["relevant"]]
    print(
        json.dumps(
            {
                "method": method,
                "language": language,
                "total": len(rows),
                "judged": len(judged),
                **{
                    metric: sum(row[metric] for row in judged) / len(judged) if judged else None
                    for metric in ("recall3", "recall5", "mrr10", "ndcg10")
                },
            }
        ),
        flush=True,
    )
